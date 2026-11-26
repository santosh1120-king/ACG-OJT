"""Unit tests for backend/agent/orchestrator/graph.py."""
import unittest
from unittest.mock import AsyncMock
from agent.orchestrator.graph import build_planning_graph, build_execution_graph


class TestWorkflowGraphs(unittest.IsolatedAsyncioTestCase):
    """Test LangGraph StateGraph construction and edge transitions."""

    async def test_planning_graph_compiles_and_runs(self):
        """Verify planning graph executes nodes in sequence to human_approval."""
        mock_load = AsyncMock(return_value={"repository_path": "/repo"})
        mock_plan = AsyncMock(return_value={"tasks": []})
        mock_architect = AsyncMock(return_value={})
        mock_gate = AsyncMock(return_value={"approval_state": "pending"})

        graph = build_planning_graph(mock_load, mock_plan, mock_architect, mock_gate)
        result = await graph.ainvoke({"run_id": "r-1", "requirement": "test", "repository_path": "/repo"})

        mock_load.assert_called_once()
        mock_plan.assert_called_once()
        mock_architect.assert_called_once()
        mock_gate.assert_called_once()
        self.assertEqual(result.get("approval_state"), "pending")

    async def test_execution_graph_success_flow(self):
        """Verify execution graph proceeds to reviewer when all tasks pass validation."""
        async def mock_select(state):
            return {"task_index": state.get("task_index", 0)}

        mock_code = AsyncMock(return_value={"patch": "diff", "patch_failed": False})
        mock_execute = AsyncMock(return_value={"patch_failed": False})
        mock_validate = AsyncMock(return_value={"validation_passed": True, "task_index": 1})
        mock_debug = AsyncMock(return_value={})
        mock_review = AsyncMock(return_value={})

        graph = build_execution_graph(
            mock_select, mock_code, mock_execute, mock_validate, mock_debug, mock_review, retry_limit=2
        )
        await graph.ainvoke({"run_id": "r-1", "tasks": [{"task_id": "t1"}], "task_index": 0})

        mock_code.assert_called_once()
        mock_execute.assert_called_once()
        mock_validate.assert_called_once()
        mock_review.assert_called_once()


if __name__ == "__main__":
    unittest.main()

