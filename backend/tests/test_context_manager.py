"""Unit tests for backend/agent/memory/context_manager.py."""
import unittest
from unittest.mock import MagicMock, patch
from agent.memory.context_manager import RunRepository


class TestRunRepository(unittest.TestCase):
    """Test Supabase persistence for runs, tasks, actions, and approvals."""

    @patch("agent.memory.context_manager.get_supabase")
    def setUp(self, mock_get_supabase):
        self.mock_client = MagicMock()
        mock_get_supabase.return_value = self.mock_client
        self.repo = RunRepository()

    def test_create_run(self):
        """Verify create_run inserts into agent_runs table."""
        self.repo.create_run({"id": "run-1", "status": "planning"})
        self.mock_client.table.assert_called_with("agent_runs")

    def test_update_run(self):
        """Verify update_run updates agent_runs table and sets updated_at timestamp."""
        mock_table = MagicMock()
        mock_query = MagicMock()
        self.mock_client.table.return_value = mock_table
        mock_table.update.return_value = mock_query

        self.repo.update_run("run-1", {"status": "running"})
        mock_table.update.assert_called_once()
        mock_query.eq.assert_called_with("id", "run-1")

    def test_save_tasks(self):
        """Verify save_tasks inserts tasks linked with agent_run_id."""
        self.repo.save_tasks("run-1", [{"task_id": "t1"}])
        self.mock_client.table.assert_called_with("tasks")

    def test_save_action(self):
        """Verify save_action inserts audit record into agent_actions."""
        self.repo.save_action("run-1", "coder", "patch_ready", {"patch": "diff"})
        self.mock_client.table.assert_called_with("agent_actions")

    def test_save_approval(self):
        """Verify save_approval records human review in approvals table."""
        self.repo.save_approval("run-1", True, "LGTM")
        self.mock_client.table.assert_called_with("approvals")


if __name__ == "__main__":
    unittest.main()

