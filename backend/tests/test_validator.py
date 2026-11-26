"""Unit tests for backend/agent/validator/validator.py."""
import unittest
from unittest.mock import AsyncMock, MagicMock
from models.agent import CommandResult, TaskPlanItem
from agent.validator.validator import ValidatorAgent


class TestValidatorAgent(unittest.IsolatedAsyncioTestCase):
    """Test execution of validation commands in Docker sandbox."""

    async def test_validate_all_pass(self):
        """Verify all exit code 0 results produce passed=True."""
        mock_executor = MagicMock()
        mock_executor.run = AsyncMock(return_value=CommandResult(command="pytest", exit_code=0, stdout="PASSED"))

        agent = ValidatorAgent(mock_executor)
        task = TaskPlanItem(task_id="t1", title="Task", description="desc", validation_commands=["pytest"])

        result = await agent.validate(task, "/repo")
        self.assertTrue(result.passed)
        self.assertEqual(result.summary, "Validation passed.")

    async def test_validate_failure(self):
        """Verify non-zero exit code produces passed=False."""
        mock_executor = MagicMock()
        mock_executor.run = AsyncMock(return_value=CommandResult(command="pytest", exit_code=1, stderr="FAILED"))

        agent = ValidatorAgent(mock_executor)
        task = TaskPlanItem(task_id="t1", title="Task", description="desc", validation_commands=["pytest"])

        result = await agent.validate(task, "/repo")
        self.assertFalse(result.passed)
        self.assertIn("Validation failed", result.summary)


if __name__ == "__main__":
    unittest.main()

