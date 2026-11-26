import asyncio
import logging
from uuid import uuid4
from models.agent import AgentEvent, AgentRunResponse, ApprovalRequest, RunStatus, StartRunRequest, TaskStatus
from agent.common.events import event_broker
from agent.coder.coder import CoderAgent
from agent.architect.architect import ArchitectAgent
from agent.debugger.debugger import DebuggerAgent
from agent.executor.executor import DockerExecutor
from agent.memory.context_manager import RunRepository
from agent.planner.planner import PlannerAgent
from agent.reviewer.reviewer import ReviewerAgent
from agent.validator.validator import ValidatorAgent
from agent.orchestrator.state import run_store
from agent.orchestrator.graph import build_execution_graph, build_planning_graph, WorkflowState
from agent.rag.retrieval import ProjectRetriever
from config import settings

logger = logging.getLogger(__name__)


class Orchestrator:
    """Coordinate planning, approval, code preparation, validation, and final review."""

    def __init__(self):
        # Initialize subagents and utility components.
        self.planner = PlannerAgent()
        self.coder = CoderAgent()
        self.architect = ArchitectAgent()
        self.retriever = ProjectRetriever()
        self.executor = DockerExecutor()
        self.validator = ValidatorAgent(self.executor)
        self.debugger = DebuggerAgent()
        self.reviewer = ReviewerAgent()
        self.repository = RunRepository()

    async def _emit(self, run: AgentRunResponse, agent: str, message: str, **payload):
        """Update active run state, publish live WebSocket event, and persist audit record in Supabase."""
        run.current_agent = agent
        event = AgentEvent(run_id=run.id, event_type="agent_transition", agent=agent, message=message, payload=payload)
        logger.info("run=%s agent=%s %s", run.id, agent, message)
        # Broadcast event asynchronously to all connected frontend WebSocket clients.
        await event_broker.publish(event)
        try:
            # Update the run's progress status in Supabase.
            self.repository.update_run(run.id, {
                "status": run.status.value,
                "current_agent": agent,
                "current_task_id": run.current_task_id,
                "retry_count": run.retry_count,
                "approval_state": run.approval_state,
            })
            # Append this action to the durable audit trail in Supabase.
            self.repository.save_action(run.id, agent, "transition", event.model_dump(mode="json"))
        except Exception:
            logger.exception("Could not persist agent event for run %s", run.id)

    async def start(self, request: StartRunRequest) -> AgentRunResponse:
        """Initialize a new workflow run and schedule the background planning graph execution."""
        # Create an initial run model with status PLANNING.
        run = AgentRunResponse(
            id=str(uuid4()),
            status=RunStatus.PLANNING,
            current_agent="planner",
            repository_path=request.repository_path,
            project_id=request.project_id,
        )
        # Store in fast memory cache for immediate access.
        run_store.put(run)
        try:
            # Persist the initial run entry into Supabase.
            self.repository.create_run({
                "id": run.id,
                "project_id": request.project_id,
                "requirement": request.requirement,
                "status": run.status.value,
                "current_agent": run.current_agent,
                "approval_state": "pending",
            })
        except Exception:
            logger.exception("Could not persist run %s", run.id)

        # Launch the asynchronous planning graph task without blocking the HTTP response.
        asyncio.create_task(self._plan(run, request))
        return run

    async def _plan(self, run: AgentRunResponse, request: StartRunRequest):
        """Run the planning StateGraph, ending at the persisted human approval gate."""
        # Node 1: RAG retrieval to load relevant codebase files.
        async def load_context(state: WorkflowState) -> dict:
            sources = self.retriever.retrieve(request.repository_path, request.requirement)
            await self._emit(run, "rag", "Retrieved project context for planning.", sources=[item["source"] for item in sources])
            return {"repository_path": request.repository_path}

        # Node 2: Planner agent generates small, ordered tasks from requirement.
        async def plan(state: WorkflowState) -> dict:
            await self._emit(run, "planner", "Planning implementation tasks.")
            run.tasks = await self.planner.plan(request.requirement)
            try:
                self.repository.save_tasks(run.id, [task.model_dump(mode="json") for task in run.tasks])
            except Exception:
                logger.exception("Could not persist tasks for run %s", run.id)
            return {"tasks": [task.model_dump(mode="json") for task in run.tasks]}

        # Node 3: Architect agent inspects repository structure and technologies.
        async def architect(state: WorkflowState) -> dict:
            architecture = await self.architect.inspect(request.repository_path)
            await self._emit(run, "architect", "Inspected repository architecture.", architecture=architecture)
            return {}

        # Node 4: Human approval gate changes run status to AWAITING_APPROVAL and pauses graph.
        async def approval_gate(state: WorkflowState) -> dict:
            run.status = RunStatus.AWAITING_APPROVAL
            await self._emit(run, "orchestrator", "Task plan is ready for human approval.", tasks=state.get("tasks", []))
            return {"approval_state": "pending"}

        try:
            # Build and invoke the planning LangGraph.
            graph = build_planning_graph(load_context, plan, architect, approval_gate)
            await graph.ainvoke({"run_id": run.id, "requirement": request.requirement, "repository_path": request.repository_path})
        except Exception as error:
            run.status = RunStatus.FAILED
            await self._emit(run, "orchestrator", "Planning failed.", error=str(error))

    async def approve(self, run_id: str, approval: ApprovalRequest, repository_path: str) -> AgentRunResponse | None:
        """Handle human approval decision: stop run if rejected, or trigger execution graph if approved."""
        run = run_store.get(run_id)
        if not run or run.status != RunStatus.AWAITING_APPROVAL:
            return None
        run.approval_state = "approved" if approval.approved else "rejected"
        try:
            # Record human review decision in Supabase.
            self.repository.save_approval(run_id, approval.approved, approval.notes)
        except Exception:
            logger.exception("Could not persist approval for run %s", run_id)

        # If rejected, mark STOPPED and finish.
        if not approval.approved:
            run.status = RunStatus.STOPPED
            await self._emit(run, "orchestrator", "Run stopped by human reviewer.")
            return run

        # If approved, mark RUNNING and launch the execution graph in the background.
        run.status = RunStatus.RUNNING
        asyncio.create_task(self._execute(run, run.repository_path or repository_path))
        return run

    async def _execute(self, run: AgentRunResponse, repository_path: str):
        """Execute the LangGraph task loop; graph edges decide transitions between tasks, retries, and review."""
        # Node 1: Select the next task to work on.
        async def select(state: WorkflowState) -> dict:
            index = state.get("task_index", 0)
            if index < len(run.tasks):
                task = run.tasks[index]
                task.status = TaskStatus.RUNNING
                run.current_task_id = task.task_id
                await self._emit(run, "orchestrator", f"Selected task: {task.title}", task_id=task.task_id)
            return {"task_index": index}

        # Node 2: Coder agent generates code changes as a unified diff patch.
        async def code(state: WorkflowState) -> dict:
            task = run.tasks[state["task_index"]]
            await self._emit(run, "coder", f"Preparing task: {task.title}", task_id=task.task_id)
            result = await self.coder.prepare(task, repository_path)
            patch = result.pop("patch", "")
            await self._emit(run, "coder", result["summary"], result=result)
            return {"patch": patch, "patch_failed": False}

        # Node 3: Docker executor applies the generated git patch in the isolated container.
        async def execute(state: WorkflowState) -> dict:
            patch = state.get("patch", "")
            if not patch:
                await self._emit(run, "executor", "No generated patch; validation will run in Docker.")
                return {"patch_failed": False}
            applied = await self.executor.run("git apply --whitespace=fix -", repository_path, patch)
            await self._emit(run, "executor", "Applied generated patch inside Docker.", execution=applied.model_dump())
            return {"patch_failed": applied.exit_code != 0, "patch_error": applied.stderr}

        # Node 4: Validator agent executes verification commands inside Docker.
        async def validate(state: WorkflowState) -> dict:
            task = run.tasks[state["task_index"]]
            if state.get("patch_failed"):
                from models.agent import ValidationResult
                validation = ValidationResult(passed=False, summary="Generated patch could not be applied safely.")
            else:
                validation = await self.validator.validate(task, repository_path)
            await self._emit(run, "validator", validation.summary, validation=validation.model_dump())
            if validation.passed:
                task.status = TaskStatus.PASSED
                # Advance to next task index on success.
                return {"validation_passed": True, "task_index": state["task_index"] + 1}
            task.status = TaskStatus.FAILED
            return {"validation_passed": False, "validation": validation.model_dump()}

        # Node 5: Debugger agent collects error diagnostics and increments retry count if checks fail.
        async def debug(state: WorkflowState) -> dict:
            from models.agent import ValidationResult
            validation = ValidationResult(**state.get("validation", {"passed": False, "summary": state.get("patch_error", "Validation failed.")}))
            diagnosis = await self.debugger.diagnose(validation)
            run.retry_count += 1
            await self._emit(run, "debugger", "Validation failed; requesting a minimal corrective patch.", diagnosis=diagnosis)
            return {"retry_count": run.retry_count}

        # Node 6: Reviewer agent reviews overall plan completion when all tasks pass.
        async def review(state: WorkflowState) -> dict:
            run.current_task_id = None
            await self._emit(run, "reviewer", "Reviewing completed implementation.")
            run.review_summary = await self.reviewer.review(run.tasks)
            run.status = RunStatus.COMPLETED
            await self._emit(run, "orchestrator", "Run completed; final release still requires human approval.", review_summary=run.review_summary)
            return {}

        try:
            # Build and invoke the execution LangGraph with bounded retries.
            graph = build_execution_graph(select, code, execute, validate, debug, review, settings.agent_max_retries)
            result = await graph.ainvoke({
                "run_id": run.id,
                "repository_path": repository_path,
                "tasks": [task.model_dump(mode="json") for task in run.tasks],
                "task_index": 0,
                "retry_count": run.retry_count,
            })
            # Check if workflow stopped due to exhausted retries or terminal failure.
            if result.get("terminal_reason"):
                run.status = RunStatus.FAILED
                await self._emit(run, "orchestrator", result["terminal_reason"])
        except Exception as error:
            run.status = RunStatus.FAILED
            await self._emit(run, "orchestrator", "Execution graph failed.", error=str(error))


orchestrator = Orchestrator()
