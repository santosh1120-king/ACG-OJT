"""Unit tests for backend/agent/orchestrator/state.py."""
import unittest
from models.agent import AgentRunResponse, RunStatus
from agent.orchestrator.state import RunStore


class TestRunStore(unittest.TestCase):
    """Test in-memory active run cache."""

    def test_put_and_get(self):
        """Verify runs placed in RunStore can be looked up by run_id."""
        store = RunStore()
        run = AgentRunResponse(
            id="run-xyz",
            status=RunStatus.PLANNING,
            current_agent="planner",
        )
        store.put(run)
        self.assertEqual(store.get("run-xyz"), run)
        self.assertIsNone(store.get("missing-id"))


if __name__ == "__main__":
    unittest.main()

