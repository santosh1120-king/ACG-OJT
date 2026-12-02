import asyncio
import logging
from datetime import datetime, timezone
from uuid import uuid4
from models.agent import (
    AgentEvent, AgentRunResponse, ApprovalRecord, ApprovalRequest, EventType, PatchArtifact, RunStatus,
    StartRunRequest, TaskStatus, ValidationRecord, ValidationResult,
)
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
from agent.orchestrator.patch_utils import parse_patch, validate_patch
from agent.rag.retrieval import ProjectRetriever
from config import settings
from services.redact import redact

logger = logging.getLogger(__name__)

APPLY_COMMAND = "git apply --whitespace=fix -"
REVERT_COMMAND = "git apply -R --whitespace=fix -"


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
        # Strong references keep background workflow tasks from being garbage-collected mid-run.
        self._background: set = set()

    def _spawn(self, coroutine):
        """Run a workflow stage in the background without blocking the HTTP request that triggered it."""
        task = asyncio.create_task(coroutine)
        self._background.add(task)
        task.add_done_callback(self._background.discard)
        return task

    async def _persist(self, function, *args, **kwargs):
        """Save to Supabase on a worker thread so slow storage never freezes live events or other requests."""
        try:
            await asyncio.to_thread(function, *args, **kwargs)
        except Exception as error:
            logger.warning("Could not persist run data: %s", redact(str(error)))

    async def _emit(self, run: AgentRunResponse, agent: str, message: str, *,
                    event_type: str = "agent_transition", **payload):
        """Update active run state, publish live WebSocket event, and persist audit record in Supabase."""
        run.current_agent = agent
        run.updated_at = datetime.now(timezone.utc)
        event = AgentEvent(run_id=run.id, event_type=str(getattr(event_type, "value", event_type)), agent=agent,
                           message=message, payload=payload)
        logger.info("run=%s agent=%s type=%s %s", run.id, agent, event.event_type, message)
        # Keep a replayable history, then broadcast to every browser watching this run or its owner's dashboard.
        run_store.add_event(event)
        await event_broker.publish(event, owner_id=run.owner_id)
        # Update the run's progress in Supabase and append this action to the durable audit trail.
        await self._persist(self.repository.update_run, run.id, {
            "status": run.status.value,
            "current_agent": agent,
            "current_task_id": run.current_task_id,
            "retry_count": run.retry_count,
            "approval_state": run.approval_state,
            "review_summary": run.review_summary,
            "plan_source": run.plan_source,
            "error": run.error,
        })
        await self._persist(self.repository.save_action, run.id, agent, event.event_type, event.model_dump(mode="json"))

    async def _set_task_status(self, run: AgentRunResponse, task, status: TaskStatus):
        """Change a task's status in memory and in storage."""
        task.status = status
        await self._persist(self.repository.update_task, run.id, task.task_id, status.value)

    async def start(self, request: StartRunRequest, owner_id: str | None = None) -> AgentRunResponse:
        """Initialize a new workflow run and schedule the background planning graph execution."""
        # Create an initial run model with status PLANNING.
        run = AgentRunResponse(
            id=str(uuid4()),
            status=RunStatus.PLANNING,
            current_agent="planner",
            repository_path=request.repository_path,
            project_id=request.project_id,
            owner_id=owner_id,
            requirement=request.requirement,
        )
        # Store in fast memory cache for immediate access.
        run_store.put(run)
        # Persist the initial run entry into Supabase.
        await self._persist(self.repository.create_run, {
            "id": run.id,
            "project_id": request.project_id,
            "owner_id": owner_id,
            "requirement": request.requirement,
            "repository_path": request.repository_path,
            "status": run.status.value,
            "current_agent": run.current_agent,
            "approval_state": "pending",
        })
        await self._emit(run, "orchestrator", "Agent run created.", event_type=EventType.RUN_CREATED)
        # The planner is the next agent to work, so it is the one reported as active.
        run.current_agent = "planner"

        # Launch the asynchronous planning graph task without blocking the HTTP response.
        self._spawn(self._plan(run, request))
        return run

    async def _plan(self, run: AgentRunResponse, request: StartRunRequest, reviewer_feedback: str | None = None):
        """Run the planning StateGraph, ending at the persisted human approval gate."""
        requirement = request.requirement
        if reviewer_feedback:
            requirement += f"\n\nThe human reviewer rejected the previous plan and asked for these changes:\n{reviewer_feedback}"
        context = {"text": ""}

        # Node 1: RAG retrieval to load relevant codebase files.
        async def load_context(state: WorkflowState) -> dict:
            sources = await asyncio.to_thread(self.retriever.retrieve, request.repository_path, requirement)
            context["text"] = "\n\n".join(f"[{item['source']['file_path']}]\n{item['content']}" for item in sources)[:6000]
            await self._emit(run, "rag", "Retrieved project context for planning.", event_type=EventType.CONTEXT_LOADED,
                             sources=[item["source"] for item in sources])
            return {"repository_path": request.repository_path}

        # Node 2: Planner agent generates small, ordered tasks from requirement.
        async def plan(state: WorkflowState) -> dict:
            await self._emit(run, "planner", "Planning implementation tasks.", event_type=EventType.PLANNING_STARTED)
            tasks, source = await self.planner.plan_with_source(requirement, context["text"])
            run.tasks = tasks
            run.plan_source = source
            dumped = [task.model_dump(mode="json") for task in run.tasks]
            if reviewer_feedback:
                await self._persist(self.repository.delete_tasks, run.id)
            await self._persist(self.repository.save_tasks, run.id, dumped)
            note = " (offline fallback plan: no AI provider key is configured)" if source == "fallback" else ""
            await self._emit(run, "planner", f"Plan generated with {len(tasks)} task(s){note}.",
                             event_type=EventType.PLAN_GENERATED, tasks=dumped, plan_source=source)
            return {"tasks": dumped}

        # Node 3: Architect agent inspects repository structure and technologies.
        async def architect(state: WorkflowState) -> dict:
            architecture = await self.architect.inspect(request.repository_path)
            await self._emit(run, "architect", "Inspected repository architecture.",
                             event_type=EventType.ARCHITECTURE_INSPECTED,
                             architecture={"technologies": architecture.get("technologies", []),
                                           "file_count": len(architecture.get("files", []))})
            return {}

        # Node 4: Human approval gate changes run status to AWAITING_APPROVAL and pauses graph.
        async def approval_gate(state: WorkflowState) -> dict:
            run.status = RunStatus.AWAITING_APPROVAL
            run.approval_state = "pending"
            await self._emit(run, "orchestrator", "Task plan is ready for human approval.",
                             event_type=EventType.REVIEW_REQUIRED, tasks=state.get("tasks", []))
            return {"approval_state": "pending"}

        try:
            # Build and invoke the planning LangGraph.
            graph = build_planning_graph(load_context, plan, architect, approval_gate)
            await graph.ainvoke({"run_id": run.id, "requirement": requirement, "repository_path": request.repository_path})
        except Exception as error:
            run.status = RunStatus.FAILED
            run.error = redact(str(error)) or "Planning failed."
            await self._emit(run, "orchestrator", "Planning failed.", event_type=EventType.RUN_FAILED, error=run.error)

    async def approve(self, run_id: str, approval: ApprovalRequest, repository_path: str) -> AgentRunResponse | None:
        """Handle the human decision: replan on requested changes, stop if rejected, or execute if approved."""
        run = run_store.get(run_id)
        if not run or run.status != RunStatus.AWAITING_APPROVAL:
            return None

        if approval.request_changes:
            decision, approved = "changes_requested", False
        elif approval.approved:
            decision, approved = "approved", True
        else:
            decision, approved = "rejected", False

        run.approval_state = decision
        run.approvals.append(ApprovalRecord(approved=approved, decision=decision, notes=approval.notes))
        # Record human review decision in Supabase.
        await self._persist(self.repository.save_approval, run_id, approved, approval.notes, decision)

        # Request changes: send the plan back to the planner with the reviewer's feedback.
        if decision == "changes_requested":
            run.status = RunStatus.PLANNING
            run.tasks = []
            await self._emit(run, "orchestrator", "Reviewer requested changes; the planner will revise the plan.",
                             event_type=EventType.CHANGES_REQUESTED, notes=approval.notes)
            request = StartRunRequest(project_id=run.project_id, requirement=run.requirement or "Revise the plan",
                                      repository_path=run.repository_path or repository_path)
            self._spawn(self._plan(run, request, approval.notes))
            return run

        # If rejected, mark STOPPED and finish.
        if not approved:
            run.status = RunStatus.STOPPED
            await self._emit(run, "orchestrator", "Run stopped by human reviewer.",
                             event_type=EventType.APPROVAL_REJECTED, notes=approval.notes)
            return run

        # If approved, mark RUNNING and launch the execution graph in the background.
        run.status = RunStatus.RUNNING
        await self._emit(run, "orchestrator", "Plan approved; starting sandbox execution.",
                         event_type=EventType.APPROVAL_GRANTED, notes=approval.notes)
        self._spawn(self._execute(run, run.repository_path or repository_path))
        return run

    async def _execute(self, run: AgentRunResponse, repository_path: str):
        """Execute the LangGraph task loop; graph edges decide transitions between tasks, retries, and review."""
        limit = settings.agent_max_retries

        # Node 1: Select the next task to work on.
        async def select(state: WorkflowState) -> dict:
            index = state.get("task_index", 0)
            if index < len(run.tasks):
                task = run.tasks[index]
                run.current_task_id = task.task_id
                await self._set_task_status(run, task, TaskStatus.RUNNING)
                await self._emit(run, "orchestrator", f"Selected task: {task.title}",
                                 event_type=EventType.TASK_STARTED, task_id=task.task_id, index=index, total=len(run.tasks))
            return {"task_index": index}

        # Node 2: Coder agent generates code changes as a unified diff patch.
        async def code(state: WorkflowState) -> dict:
            task = run.tasks[state["task_index"]]
            attempt = state.get("retry_count", 0)

            # A retry starts from the original files: undo the failed attempt before the coder reads the workspace.
            if state.get("applied_patch"):
                reverted = await self.executor.run(REVERT_COMMAND, repository_path, state["applied_patch"])
                await self._emit(run, "executor", "Reverted the failed attempt before retrying.",
                                 event_type=EventType.EXECUTION_COMPLETED, execution=reverted.model_dump(), revert=True)
                if reverted.exit_code != 0:
                    return {"patch": "", "patch_failed": True, "retryable": False,
                            "patch_error": "Could not revert the previous attempt; manual cleanup is required.\n" + reverted.stderr}

            await self._emit(run, "coder", f"Preparing task: {task.title}", event_type=EventType.CODING_STARTED,
                             task_id=task.task_id, attempt=attempt)
            try:
                result = await self.coder.prepare(task, repository_path, state.get("feedback", ""))
            except Exception as error:
                message = redact(f"{type(error).__name__}: {error}")
                await self._emit(run, "coder", "Code generation failed.", event_type=EventType.CODING_FAILED,
                                 task_id=task.task_id, error=message)
                return {"patch": "", "patch_failed": True, "patch_error": f"Code generation failed: {message}",
                        "applied_patch": ""}

            patch = result.get("patch", "") or ""
            if result.get("provider_missing"):
                await self._emit(run, "coder", result["summary"], event_type=EventType.CODING_FAILED, task_id=task.task_id)
                return {"patch": "", "patch_failed": True, "patch_error": result["summary"],
                        "fatal_reason": result["summary"], "applied_patch": ""}

            problem = validate_patch(patch)
            if problem:
                await self._emit(run, "coder", f"The generated patch was rejected: {problem}",
                                 event_type=EventType.CODING_FAILED, task_id=task.task_id)
                return {"patch": "", "patch_failed": True, "patch_error": f"Patch rejected: {problem}", "applied_patch": ""}

            files = parse_patch(patch)
            run.patches.append(PatchArtifact(task_id=task.task_id, attempt=attempt, summary=result.get("summary", ""),
                                             modified_files=[item["path"] for item in files], patch=patch))
            for item in files:
                kind = EventType.FILE_CREATED if item["change"] == "created" else EventType.FILE_MODIFIED
                await self._emit(run, "coder", f"{item['change'].capitalize()} {item['path']}", event_type=kind,
                                 task_id=task.task_id, path=item["path"], change=item["change"])
            await self._emit(run, "coder", result.get("summary", "Patch prepared."), event_type=EventType.CODING_COMPLETED,
                             task_id=task.task_id, files=[item["path"] for item in files], patch_chars=len(patch))
            return {"patch": patch, "patch_failed": False, "patch_error": "", "applied_patch": ""}

        # Node 3: Docker executor applies the generated git patch in the isolated container.
        async def execute(state: WorkflowState) -> dict:
            if state.get("patch_failed"):
                return {}
            patch = state.get("patch", "")
            task = run.tasks[state["task_index"]]
            await self._emit(run, "executor", "Applying generated patch inside the Docker sandbox.",
                             event_type=EventType.EXECUTION_STARTED, task_id=task.task_id)
            applied = await self.executor.run(APPLY_COMMAND, repository_path, patch)
            ok = applied.exit_code == 0
            if run.patches and run.patches[-1].task_id == task.task_id:
                run.patches[-1].applied = ok
                await self._persist(self.repository.save_artifact, run.id, "patch",
                                    f"{task.task_id}-attempt-{run.patches[-1].attempt}", run.patches[-1].model_dump(mode="json"))
            await self._emit(run, "executor", "Patch applied in Docker." if ok else "Patch could not be applied.",
                             event_type=EventType.EXECUTION_COMPLETED, task_id=task.task_id, execution=applied.model_dump())
            return {"patch_failed": not ok, "patch_error": "" if ok else applied.stderr,
                    "applied_patch": patch if ok else ""}

        # Node 4: Validator agent executes verification commands inside Docker.
        async def validate(state: WorkflowState) -> dict:
            index = state["task_index"]
            task = run.tasks[index]
            attempt = state.get("retry_count", 0)
            if state.get("patch_failed"):
                validation = ValidationResult(passed=False, summary=state.get("patch_error") or "No change could be applied.")
            else:
                await self._emit(run, "validator", "Running validation commands in Docker.", event_type=EventType.TEST_STARTED,
                                 task_id=task.task_id, commands=task.validation_commands or ["python -m compileall ."])
                validation = await self.validator.validate(task, repository_path)
            record = ValidationRecord(task_id=task.task_id, attempt=attempt, passed=validation.passed,
                                      summary=validation.summary, results=validation.results)
            run.validations.append(record)
            await self._persist(self.repository.save_artifact, run.id, "validation",
                                f"{task.task_id}-attempt-{attempt}", record.model_dump(mode="json"))
            await self._emit(run, "validator", validation.summary,
                             event_type=EventType.TEST_PASSED if validation.passed else EventType.TEST_FAILED,
                             task_id=task.task_id, validation=validation.model_dump())
            if validation.passed:
                await self._set_task_status(run, task, TaskStatus.PASSED)
                await self._emit(run, "orchestrator", f"Task completed: {task.title}",
                                 event_type=EventType.TASK_COMPLETED, task_id=task.task_id)
                # Advance to the next task and reset per-task retry state.
                return {"validation_passed": True, "task_index": index + 1, "retry_count": 0, "applied_patch": "",
                        "patch": "", "patch_failed": False, "patch_error": "", "feedback": "", "retryable": True,
                        "fatal_reason": ""}
            return {"validation_passed": False, "validation": validation.model_dump()}

        # Node 5: Debugger agent diagnoses the failure and prepares feedback for a bounded retry.
        async def debug(state: WorkflowState) -> dict:
            task = run.tasks[state["task_index"]]
            validation = ValidationResult(**(state.get("validation") or {"passed": False, "summary": state.get("patch_error", "Validation failed.")}))
            await self._emit(run, "debugger", "Analysing the failure.", event_type=EventType.DEBUGGING_STARTED, task_id=task.task_id)
            diagnosis = await self.debugger.diagnose(validation, state.get("patch_error", ""), state.get("fatal_reason", ""))
            attempts = state.get("retry_count", 0) + 1
            run.retry_count += 1
            # An earlier stage may already have ruled out retrying (for example a failed revert); never undo that.
            retryable = bool(diagnosis["retryable"] and state.get("retryable", True))
            will_retry = retryable and attempts <= limit
            await self._set_task_status(run, task, TaskStatus.RETRYING if will_retry else TaskStatus.FAILED)
            await self._emit(run, "debugger", diagnosis["summary"], event_type=EventType.DEBUGGING_COMPLETED,
                             task_id=task.task_id, diagnosis={key: diagnosis[key] for key in ("category", "retryable", "summary")})
            if will_retry:
                await self._emit(run, "debugger", f"Retry {attempts} of {limit}: requesting a corrective patch.",
                                 event_type=EventType.RETRY_STARTED, task_id=task.task_id, attempt=attempts, limit=limit)
            return {"retry_count": attempts, "feedback": self.debugger.feedback_for_coder(diagnosis),
                    "retryable": retryable, "patch_failed": False}

        # Node 6: Reviewer agent reviews overall plan completion when all tasks pass.
        async def review(state: WorkflowState) -> dict:
            run.current_task_id = None
            await self._emit(run, "reviewer", "Reviewing completed implementation.", event_type=EventType.REVIEW_STARTED)
            run.review_summary = await self.reviewer.review(run.tasks, run.patches, run.retry_count)
            run.status = RunStatus.COMPLETED
            await self._emit(run, "orchestrator", "Run completed; changes are ready for human review.",
                             event_type=EventType.RUN_COMPLETED, review_summary=run.review_summary)
            return {}

        # Each task can use (1 + retries) attempts of four nodes, plus task selection and the final review.
        steps = len(run.tasks) * ((limit + 1) * 4 + 1) + 10
        try:
            # Build and invoke the execution LangGraph with bounded retries.
            graph = build_execution_graph(select, code, execute, validate, debug, review, limit)
            result = await graph.ainvoke({
                "run_id": run.id,
                "repository_path": repository_path,
                "tasks": [task.model_dump(mode="json") for task in run.tasks],
                "task_index": 0,
                "retry_count": 0,
            }, config={"recursion_limit": steps})
            # Check if workflow stopped due to exhausted retries or terminal failure.
            if result.get("terminal_reason"):
                run.status = RunStatus.FAILED
                run.error = result["terminal_reason"]
                await self._emit(run, "orchestrator", result["terminal_reason"], event_type=EventType.RUN_FAILED)
        except Exception as error:
            run.status = RunStatus.FAILED
            run.error = redact(f"{type(error).__name__}: {error}")
            await self._emit(run, "orchestrator", "Execution graph failed.", event_type=EventType.RUN_FAILED, error=run.error)


orchestrator = Orchestrator()
