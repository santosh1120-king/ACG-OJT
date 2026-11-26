"""Unit tests for backend/agent/debugger/debugger.py."""
import unittest
from models.agent import CommandResult, ValidationResult
from agent.debugger.debugger import DebuggerAgent


class TestDebuggerAgent(unittest.IsolatedAsyncioTestCase):
    """Test failure diagnosis from validation command output."""

    async def test_diagnose_isolates_failures(self):
        """Verify diagnose filters out passing commands and extracts stderr from failed ones."""
        agent = DebuggerAgent()
        validation = ValidationResult(
            passed=False,
            summary="1 test failed",
            results=[
                CommandResult(command="pytest tests/pass_test.py", stdout="OK", exit_code=0),
                CommandResult(command="pytest tests/fail_test.py", stderr="AssertionError: Expected 1 got 2", exit_code=1),
            ],
        )

        diagnosis = await agent.diagnose(validation)
        self.assertEqual(len(diagnosis["failures"]), 1)
        self.assertEqual(diagnosis["failures"][0]["command"], "pytest tests/fail_test.py")
        self.assertIn("AssertionError", diagnosis["failures"][0]["stderr"])


if __name__ == "__main__":
    unittest.main()

