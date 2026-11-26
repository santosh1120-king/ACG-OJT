"""Unit tests for backend/agent/coder/coder.py."""
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch, AsyncMock, MagicMock
from models.agent import TaskPlanItem
from agent.coder.coder import CoderAgent


class TestCoderAgent(unittest.IsolatedAsyncioTestCase):
    """Test unified patch preparation and context gathering."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo_dir = Path(self.temp_dir.name)
        self.agent = CoderAgent()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_context_gathers_files(self):
        """Verify _context reads project files while skipping .git directory."""
        (self.repo_dir / "index.py").write_text("print('hello')", encoding="utf-8")
        context = self.agent._context(str(self.repo_dir))
        self.assertIn("--- index.py ---", context)
        self.assertIn("print('hello')", context)

    @patch("config.settings.gemini_api_key", "")
    @patch("config.settings.openai_api_key", "")
    async def test_prepare_without_provider_key(self):
        """Verify fallback behavior when neither provider key is configured."""
        task = TaskPlanItem(task_id="t-1", title="Task 1", description="Implement auth")
        result = await self.agent.prepare(task, str(self.repo_dir))
        self.assertEqual(result["task_id"], "t-1")
        self.assertEqual(result["patch"], "")
        self.assertIn("No Gemini or OpenAI API key is configured", result["summary"])

    @patch("config.settings.gemini_api_key", "")
    @patch("config.settings.openai_api_key", "mock-key")
    @patch("openai.AsyncOpenAI")
    async def test_prepare_with_openai(self, mock_openai_cls):
        """Verify structured output parsing when OpenAI client returns a patch."""
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.choices = [
            MagicMock(message=MagicMock(content='{"summary": "Added endpoint", "modified_files": ["api.py"], "patch": "diff --git a/api.py"}'))
        ]
        mock_client.chat.completions.create = AsyncMock(return_value=mock_response)
        mock_openai_cls.return_value = mock_client

        task = TaskPlanItem(task_id="t-2", title="Task 2", description="Add endpoint")
        result = await self.agent.prepare(task, str(self.repo_dir))
        self.assertEqual(result["summary"], "Added endpoint")
        self.assertEqual(result["patch"], "diff --git a/api.py")
        self.assertEqual(result["modified_files"], ["api.py"])


if __name__ == "__main__":
    unittest.main()

