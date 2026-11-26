"""Unit tests for backend/agent/architect/architect.py."""
import unittest
import tempfile
from pathlib import Path
from agent.architect.architect import ArchitectAgent


class TestArchitectAgent(unittest.IsolatedAsyncioTestCase):
    """Test repository technology detection and file layout inspection."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo_dir = Path(self.temp_dir.name)
        self.agent = ArchitectAgent()

    def tearDown(self):
        self.temp_dir.cleanup()

    async def test_inspect_detects_technologies(self):
        """Verify architect inspect detects Python, frontend, and Dockerfile markers."""
        (self.repo_dir / "src").mkdir()
        (self.repo_dir / "src" / "index.js").touch()
        (self.repo_dir / "backend").mkdir()
        (self.repo_dir / "backend" / "server.py").touch()
        (self.repo_dir / "Dockerfile").touch()

        # Ignored directory that should not be tracked
        (self.repo_dir / "node_modules").mkdir()
        (self.repo_dir / "node_modules" / "vendor.js").touch()

        summary = await self.agent.inspect(str(self.repo_dir))
        self.assertIn("python", summary["technologies"])
        self.assertIn("javascript", summary["technologies"])
        self.assertIn("frontend", summary["technologies"])
        self.assertIn("docker", summary["technologies"])

        # Check ignored files are excluded
        self.assertFalse(any("node_modules" in f for f in summary["files"]))


if __name__ == "__main__":
    unittest.main()

