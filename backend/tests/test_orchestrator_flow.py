"""End-to-end workflow tests: real LangGraph graphs and orchestrator, stubbed LLM and Docker, fake database."""
import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from agent.orchestrator.orchestrator import APPLY_COMMAND, REVERT_COMMAND, Orchestrator
from agent.orchestrator.state import run_store
from config import settings
from models.agent import ApprovalRequest, CommandResult, RunStatus, StartRunRequest, TaskPlanItem, TaskStatus
from tests.fake_postgrest import FakePostgrest

PATCH_ONE = "diff --git a/hello.py b/hello.py\nnew file mode 100644\n--- /dev/null\n+++ b/hello.py\n@@ -0,0 +1 @@\n+print('hi')\n"
PATCH_TWO = "diff --git a/hello.py b/hello.py\nnew file mode 100644\n--- /dev/null\n+++ b/hello.py\n@@ -0,0 +1 @@\n+print('fixed')\n"


def task(number: int, **extra) -> TaskPlanItem:
    return TaskPlanItem(task_id=f"task-{number}", title=f"Task {number}", description="Do it",
                        validation_commands=["pytest -q"], **extra)


class FlowTestCase(unittest.IsolatedAsyncioTestCase):
    """Builds an orchestrator whose agents are stubs, then drives a whole run."""

    def setUp(self):
        self.db = FakePostgrest()
        self._uninstall = self.db.install()
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = str(Path(self._tmp.name).resolve())
        self.user = self.db.seed("users", email="a@x.com", name="A", google_id="g")
        self.project = self.db.seed("projects", owner_id=self.user["id"], name="P", repository_path=self.repo)
        run_store.runs.clear()
        run_store.events.clear()
        self.orch = Orchestrator()
        self.orch.retriever.retrieve = MagicMock(return_value=[])
        self.orch.architect.inspect = AsyncMock(return_value={"technologies": ["python"], "files": ["a.py"]})
        self.orch.planner.plan_with_source = AsyncMock(return_value=([task(1)], "openai"))
        self.commands: list[tuple[str, str | None]] = []
        self.validation_exit_codes: list[int] = []   # consumed one per validation command run
        self.orch.executor.run = self._fake_run
        self.orch.validator.executor = self.orch.executor
        self.coder_calls: list[str] = []

    def tearDown(self):
        self._uninstall()
        self._tmp.cleanup()
        run_store.runs.clear()
        run_store.events.clear()

    async def _fake_run(self, command, repository_path, input_text=None):
        self.commands.append((command, input_text))
        if command in (APPLY_COMMAND, REVERT_COMMAND):
            return CommandResult(command=command, exit_code=0)
        code = self.validation_exit_codes.pop(0) if self.validation_exit_codes else 0
        return CommandResult(command=command, exit_code=code, stdout="out", stderr="err" if code else "")

    def coder(self, *patches, **kw):
        """Install a coder stub returning the given patches in order."""
        async def prepare(task_item, repository_path, feedback=""):
            self.coder_calls.append(feedback)
            index = min(len(self.coder_calls) - 1, len(patches) - 1)
            return {"task_id": task_item.task_id, "summary": "Prepared", "modified_files": ["hello.py"], "patch": patches[index], **kw}
        self.orch.coder.prepare = prepare

    async def start(self, requirement="Add a hello module please") -> "AgentRunResponse":
        request = StartRunRequest(project_id=self.project["id"], requirement=requirement, repository_path=self.repo)
        run = await self.orch.start(request, owner_id=self.user["id"])
        await self.settle()
        return run

    async def settle(self):
        while self.orch._background:
            await asyncio.gather(*list(self.orch._background))

    async def approve(self, run, **kw):
        result = await self.orch.approve(run.id, ApprovalRequest(**kw), self.repo)
        await self.settle()
        return result

    def event_types(self, run) -> list[str]:
        return [event.event_type for event in run_store.get_events(run.id)]


class TestPlanningPhase(FlowTestCase):

    async def test_planning_stops_at_the_approval_gate_with_a_persisted_plan(self):
        run = await self.start()
        self.assertEqual(run.status, RunStatus.AWAITING_APPROVAL)
        self.assertEqual(run.plan_source, "openai")
        types = self.event_types(run)
        self.assertEqual(types[:6], ["RUN_CREATED", "CONTEXT_LOADED", "PLANNING_STARTED", "PLAN_GENERATED",
                                     "ARCHITECTURE_INSPECTED", "REVIEW_REQUIRED"])
        self.assertEqual(len(self.db.tables["tasks"]), 1)
        stored = self.db.tables["agent_runs"][0]
        self.assertEqual(stored["status"], "awaiting_approval")
        self.assertEqual(stored["owner_id"], self.user["id"])
        self.assertEqual(stored["plan_source"], "openai")
        # Nothing may run in the sandbox before a human approves.
        self.assertEqual(self.commands, [])

    async def test_planner_failure_marks_run_failed_with_redacted_error(self):
        secret = "sk-super-secret-key-123456"
        self.orch.planner.plan_with_source = AsyncMock(side_effect=RuntimeError(f"quota exceeded for key {secret}"))
        with patch.object(settings, "openai_api_key", secret):
            run = await self.start()
        self.assertEqual(run.status, RunStatus.FAILED)
        self.assertNotIn(secret, run.error)
        self.assertIn("RUN_FAILED", self.event_types(run))
        self.assertNotIn(secret, str(self.db.tables["agent_actions"]))

    async def test_reject_stops_the_run_without_executing_anything(self):
        run = await self.start()
        await self.approve(run, approved=False, notes="Not now")
        self.assertEqual(run.status, RunStatus.STOPPED)
        self.assertEqual(self.commands, [])
        self.assertIn("APPROVAL_REJECTED", self.event_types(run))
        self.assertEqual(run.approvals[0].decision, "rejected")
        self.assertEqual(self.db.tables["approvals"][0]["decision"], "rejected")

    async def test_cannot_approve_twice(self):
        run = await self.start()
        self.coder(PATCH_ONE)
        await self.approve(run, approved=True)
        self.assertIsNone(await self.orch.approve(run.id, ApprovalRequest(approved=True), self.repo))

    async def test_request_changes_replans_with_feedback_and_replaces_stored_tasks(self):
        run = await self.start()
        self.orch.planner.plan_with_source = AsyncMock(return_value=([task(1), task(2)], "openai"))
        await self.approve(run, request_changes=True, notes="Split this into two steps")
        # The planner received the reviewer's feedback and the run is waiting for approval again.
        requirement_sent = self.orch.planner.plan_with_source.call_args.args[0]
        self.assertIn("Split this into two steps", requirement_sent)
        self.assertEqual(run.status, RunStatus.AWAITING_APPROVAL)
        self.assertEqual(len(run.tasks), 2)
        self.assertEqual(len(self.db.tables["tasks"]), 2)   # old plan replaced, not duplicated
        self.assertIn("CHANGES_REQUESTED", self.event_types(run))
        self.assertEqual(run.approvals[0].decision, "changes_requested")


class TestExecutionPhase(FlowTestCase):

    async def test_patch_reaches_docker_executor_and_run_completes(self):
        """Regression: LangGraph dropped undeclared state keys, so the patch never reached the executor."""
        self.coder(PATCH_ONE)
        run = await self.start()
        await self.approve(run, approved=True)
        self.assertEqual(run.status, RunStatus.COMPLETED, run.error)
        applied = [text for command, text in self.commands if command == APPLY_COMMAND]
        self.assertEqual(applied, [PATCH_ONE])
        self.assertEqual(run.tasks[0].status, TaskStatus.PASSED)
        self.assertTrue(run.patches[0].applied)
        self.assertEqual(run.patches[0].modified_files, ["hello.py"])
        self.assertTrue(run.validations[0].passed)
        self.assertIn("passed sandbox validation", run.review_summary)
        types = self.event_types(run)
        for expected in ["APPROVAL_GRANTED", "TASK_STARTED", "CODING_STARTED", "FILE_CREATED", "CODING_COMPLETED",
                         "EXECUTION_STARTED", "EXECUTION_COMPLETED", "TEST_STARTED", "TEST_PASSED", "TASK_COMPLETED",
                         "RUN_COMPLETED"]:
            self.assertIn(expected, types)
        # History is durable: patch + validation artifacts and the persisted task status.
        self.assertEqual({a["artifact_type"] for a in self.db.tables["artifacts"]}, {"patch", "validation"})
        self.assertEqual(self.db.tables["tasks"][0]["status"], "passed")
        self.assertEqual(self.db.tables["agent_runs"][0]["status"], "completed")

    async def test_failed_validation_retries_with_failure_output_and_reverts_the_failed_attempt(self):
        self.coder(PATCH_ONE, PATCH_TWO)
        self.validation_exit_codes = [1, 0]
        run = await self.start()
        await self.approve(run, approved=True)
        self.assertEqual(run.status, RunStatus.COMPLETED, run.error)
        self.assertEqual(len(self.coder_calls), 2)
        self.assertEqual(self.coder_calls[0], "")
        # The second attempt was told why the first one failed (previously the coder never saw the error).
        self.assertIn("pytest -q", self.coder_calls[1])
        self.assertIn("exit 1", self.coder_calls[1])
        reverted = [text for command, text in self.commands if command == REVERT_COMMAND]
        self.assertEqual(reverted, [PATCH_ONE])
        # Revert happens before the second patch is applied.
        order = [command for command, _ in self.commands if command in (APPLY_COMMAND, REVERT_COMMAND)]
        self.assertEqual(order, [APPLY_COMMAND, REVERT_COMMAND, APPLY_COMMAND])
        self.assertEqual(run.retry_count, 1)
        types = self.event_types(run)
        self.assertIn("TEST_FAILED", types)
        self.assertIn("DEBUGGING_STARTED", types)
        self.assertIn("RETRY_STARTED", types)

    async def test_retries_are_bounded_and_the_run_fails(self):
        self.coder(PATCH_ONE)
        self.validation_exit_codes = [1] * 20
        with patch.object(settings, "agent_max_retries", 2):
            run = await self.start()
            await self.approve(run, approved=True)
        self.assertEqual(run.status, RunStatus.FAILED)
        self.assertEqual(len(self.coder_calls), 3)            # 1 attempt + 2 retries, never more
        self.assertEqual(run.tasks[0].status, TaskStatus.FAILED)
        self.assertIn("Retry limit exhausted", run.error)
        self.assertIn("RUN_FAILED", self.event_types(run))
        self.assertEqual(self.db.tables["agent_runs"][0]["status"], "failed")

    async def test_unavailable_docker_fails_fast_without_burning_retries(self):
        self.coder(PATCH_ONE)
        self.validation_exit_codes = [127] * 5
        run = await self.start()
        await self.approve(run, approved=True)
        self.assertEqual(run.status, RunStatus.FAILED)
        self.assertEqual(len(self.coder_calls), 1)
        self.assertIn("human intervention", run.error)

    async def test_missing_llm_key_fails_honestly_instead_of_reporting_success(self):
        self.coder("", provider_missing=True, summary="No Gemini or OpenAI API key is configured; no implementation patch was generated.")
        run = await self.start()
        await self.approve(run, approved=True)
        self.assertEqual(run.status, RunStatus.FAILED)
        self.assertEqual(run.tasks[0].status, TaskStatus.FAILED)
        self.assertEqual(len(self.coder_calls), 1)
        self.assertEqual([c for c, _ in self.commands], [])   # no validation was run against unchanged code

    async def test_unsafe_generated_patch_is_rejected_before_touching_the_workspace(self):
        evil = "diff --git a/../outside.py b/../outside.py\nnew file mode 100644\n--- /dev/null\n+++ b/../outside.py\n@@ -0,0 +1 @@\n+x\n"
        self.coder(evil)
        with patch.object(settings, "agent_max_retries", 1):
            run = await self.start()
            await self.approve(run, approved=True)
        self.assertEqual(run.status, RunStatus.FAILED)
        self.assertEqual([c for c, _ in self.commands if c == APPLY_COMMAND], [])
        self.assertIn("CODING_FAILED", self.event_types(run))

    async def test_coder_exception_is_retried_then_fails_with_redacted_message(self):
        secret = "gemini-key-abcdefgh"
        async def broken(*args, **kwargs):
            raise RuntimeError(f"401 for key {secret}")
        self.orch.coder.prepare = broken
        with patch.object(settings, "gemini_api_key", secret), patch.object(settings, "agent_max_retries", 1):
            run = await self.start()
            await self.approve(run, approved=True)
        self.assertEqual(run.status, RunStatus.FAILED)
        self.assertNotIn(secret, str(self.db.tables["agent_actions"]))
        self.assertNotIn(secret, run.error or "")

    async def test_plans_larger_than_langgraphs_default_recursion_limit_complete(self):
        """Regression: LangGraph aborts after 25 steps by default, which broke any plan of six or more tasks."""
        self.orch.planner.plan_with_source = AsyncMock(return_value=([task(n) for n in range(1, 11)], "openai"))
        self.coder(PATCH_ONE)
        run = await self.start()
        await self.approve(run, approved=True)
        self.assertEqual(run.status, RunStatus.COMPLETED, run.error)
        self.assertEqual([t.status for t in run.tasks], [TaskStatus.PASSED] * 10)

    async def test_retry_count_is_per_task_so_a_later_task_still_gets_its_retries(self):
        self.orch.planner.plan_with_source = AsyncMock(return_value=([task(1), task(2)], "openai"))
        self.coder(PATCH_ONE)
        # task-1 fails twice then passes; task-2 fails twice then passes. Limit 2 allows this only if counted per task.
        self.validation_exit_codes = [1, 1, 0, 1, 1, 0]
        with patch.object(settings, "agent_max_retries", 2):
            run = await self.start()
            await self.approve(run, approved=True)
        self.assertEqual(run.status, RunStatus.COMPLETED, run.error)
        self.assertEqual(run.retry_count, 4)


if __name__ == "__main__":
    unittest.main()
