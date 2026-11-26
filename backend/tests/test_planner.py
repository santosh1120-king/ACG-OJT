"""Unit tests for backend/agent/planner/planner.py."""
import unittest
from unittest.mock import patch, AsyncMock, MagicMock
from models.agent import TaskPlanItem
from agent.planner.planner import PlannerAgent


class TestPlannerAgent(unittest.IsolatedAsyncioTestCase):
    """Test task breakdown generation with OpenAI and offline fallback."""

    @patch("config.settings.gemini_api_key", "")
    @patch("config.settings.openai_api_key", "")
    async def test_plan_fallback_without_openai(self):
        """Verify fallback plan is generated when no OpenAI key is set."""
        planner = PlannerAgent()
        tasks = await planner.plan("Implement user profile page")
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].task_id, "task-1")
        self.assertEqual(tasks[0].validation_commands, ["python -m compileall ."])

    @patch("config.settings.gemini_api_key", "")
    @patch("config.settings.openai_api_key", "mock-openai-key")
    @patch("langchain_openai.ChatOpenAI")
    async def test_plan_with_structured_output(self, mock_chat_openai):
        """Verify structured output invocation returns planned task list."""
        mock_model = MagicMock()
        mock_structured_planner = MagicMock()

        mock_plan_result = MagicMock()
        mock_plan_result.tasks = [
            TaskPlanItem(task_id="task-1", title="Task 1", description="Desc 1"),
            TaskPlanItem(task_id="task-2", title="Task 2", description="Desc 2"),
        ]
        mock_structured_planner.ainvoke = AsyncMock(return_value=mock_plan_result)
        mock_model.with_structured_output.return_value = mock_structured_planner
        mock_chat_openai.return_value = mock_model

        planner = PlannerAgent()
        tasks = await planner.plan("Build feature XYZ")
        self.assertEqual(len(tasks), 2)
        self.assertEqual(tasks[0].title, "Task 1")
        self.assertEqual(tasks[1].title, "Task 2")


if __name__ == "__main__":
    unittest.main()

