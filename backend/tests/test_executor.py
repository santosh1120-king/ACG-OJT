"""Unit tests for backend/agent/executor/executor.py."""
import unittest
import asyncio
from unittest.mock import patch, AsyncMock, MagicMock
from agent.executor.executor import DockerExecutor


class TestDockerExecutor(unittest.IsolatedAsyncioTestCase):
    """Test sandboxed command execution and error handling."""

    def setUp(self):
        self.executor = DockerExecutor()

    async def test_run_rejects_unsafe_command(self):
        """Verify command violating policy is rejected without starting Docker."""
        result = await self.executor.run("rm -rf /workspace", "/tmp")
        self.assertEqual(result.exit_code, 126)
        self.assertIn("violates sandbox policy", result.stderr)

    @patch("asyncio.create_subprocess_exec")
    async def test_run_success(self, mock_subprocess):
        """Verify successful command output capture and exit code."""
        mock_proc = MagicMock()
        mock_proc.communicate = AsyncMock(return_value=(b"Success output\n", b""))
        mock_proc.returncode = 0
        mock_subprocess.return_value = mock_proc

        result = await self.executor.run("python -m compileall .", "/tmp/repo")
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.stdout, "Success output\n")
        self.assertEqual(result.stderr, "")
        self.assertFalse(result.timed_out)

    @patch("asyncio.create_subprocess_exec")
    async def test_run_timeout(self, mock_subprocess):
        """Verify command timing out kills the process and returns exit code 124."""
        mock_proc = MagicMock()
        mock_proc.communicate = AsyncMock(side_effect=asyncio.TimeoutError())
        mock_proc.kill = MagicMock()
        mock_proc.wait = AsyncMock()
        mock_subprocess.return_value = mock_proc

        result = await self.executor.run("sleep 300", "/tmp/repo")
        self.assertEqual(result.exit_code, 124)
        self.assertTrue(result.timed_out)
        self.assertIn("timed out", result.stderr)
        mock_proc.kill.assert_called_once()

    @patch("asyncio.create_subprocess_exec")
    async def test_run_docker_not_found(self, mock_subprocess):
        """Verify missing Docker CLI returns exit code 127."""
        mock_subprocess.side_effect = FileNotFoundError()

        result = await self.executor.run("git status", "/tmp/repo")
        self.assertEqual(result.exit_code, 127)
        self.assertIn("Docker is not installed or unavailable", result.stderr)


if __name__ == "__main__":
    unittest.main()

