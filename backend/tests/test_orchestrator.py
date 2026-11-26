"""Unit tests for backend/agent/orchestrator/orchestrator.py."""
import unittest
from unittest.mock import patch, AsyncMock, MagicMock
from models.agent import ApprovalRequest, RunStatus, StartRunRequest
from agent.orchestrator.orchestrator import Orchestrator


class TestOrchestrator(unittest.IsolatedAsyncioTestCase):
    """Test orchestrator lifecycle, event emission, approval gate, and background tasks."""

    def setUp(self):
        self.orchestrator = Orchestrator()

    @patch("agent.orchestrator.orchestrator.event_broker.publish", new_callable=AsyncMock)
    async def test_emit_updates_and_publishes(self, mock_publish):
        """Verify _emit updates run agent, broadcasts event, and updates repository."""
        run = MagicMock()
        run.id = "run-emit-1"
        run.status.value = "running"
        run.current_task_id = "task-1"
        run.retry_count = 0
        run.approval_state = "pending"

        self.orchestrator.repository = MagicMock()
        await self.orchestrator._emit(run, "coder", "Generating patch")

        self.assertEqual(run.current_agent, "coder")
        mock_publish.assert_called_once()
        self.orchestrator.repository.update_run.assert_called_once()

    @patch("asyncio.create_task")
    async def test_start_creates_run_and_schedules_plan(self, mock_create_task):
        """Verify start creates RunStatus.PLANNING and launches _plan background task."""
        self.orchestrator.repository = MagicMock()
        request = StartRunRequest(requirement="Feature requirement here", repository_path="/workspace")

        response = await self.orchestrator.start(request)
        self.assertEqual(response.status, RunStatus.PLANNING)
        self.assertEqual(response.current_agent, "planner")
        mock_create_task.assert_called_once()

    @patch("asyncio.create_task")
    async def test_approve_accepts_and_executes(self, mock_create_task):
        """Verify approving an awaiting run changes state to approved and starts _execute."""
        run = MagicMock()
        run.id = "run-app-1"
        run.status = RunStatus.AWAITING_APPROVAL
        run.repository_path = "/workspace"

        with patch("agent.orchestrator.orchestrator.run_store.get", return_value=run):
            self.orchestrator.repository = MagicMock()
            approval = ApprovalRequest(approved=True, notes="Looks good")
            result = await self.orchestrator.approve("run-app-1", approval, "/workspace")

            self.assertEqual(result.approval_state, "approved")
            self.assertEqual(result.status, RunStatus.RUNNING)
            mock_create_task.assert_called_once()

    async def test_approve_rejects_and_stops(self):
        """Verify rejecting an awaiting run changes state to stopped without execution."""
        run = MagicMock()
        run.id = "run-rej-1"
        run.status = RunStatus.AWAITING_APPROVAL

        with patch("agent.orchestrator.orchestrator.run_store.get", return_value=run):
            self.orchestrator.repository = MagicMock()
            self.orchestrator._emit = AsyncMock()
            approval = ApprovalRequest(approved=False, notes="Needs rework")
            result = await self.orchestrator.approve("run-rej-1", approval, "/workspace")

            self.assertEqual(result.approval_state, "rejected")
            self.assertEqual(result.status, RunStatus.STOPPED)


if __name__ == "__main__":
    unittest.main()

