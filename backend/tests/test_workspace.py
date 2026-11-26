"""Unit tests for backend/services/workspace.py."""
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from fastapi import HTTPException
from services.workspace import WorkspaceService


class TestWorkspaceService(unittest.TestCase):
    """Test directory path containment and resolution security."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root_path = Path(self.temp_dir.name).resolve()
        self.service = WorkspaceService()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_resolve_repository_valid(self):
        """Verify valid repository directory inside workspace root resolves successfully."""
        repo_dir = self.root_path / "project-a"
        repo_dir.mkdir()

        with patch("config.Settings.workspace_root_path", return_value=self.root_path):
            resolved = self.service.resolve_repository(str(repo_dir))
            self.assertEqual(resolved, repo_dir)

    def test_resolve_repository_traversal_blocked(self):
        """Verify attempting to escape workspace root raises HTTP 422."""
        outside_dir = self.root_path.parent

        with patch("config.Settings.workspace_root_path", return_value=self.root_path):
            with self.assertRaises(HTTPException) as ctx:
                self.service.resolve_repository(str(outside_dir))
            self.assertEqual(ctx.exception.status_code, 422)
            self.assertIn("outside the configured agent workspace", ctx.exception.detail)

    def test_resolve_repository_not_a_directory_raises_422(self):
        """Verify resolving a non-existent directory raises HTTP 422."""
        non_existent = self.root_path / "does-not-exist"

        with patch("config.Settings.workspace_root_path", return_value=self.root_path):
            with self.assertRaises(HTTPException) as ctx:
                self.service.resolve_repository(str(non_existent))
            self.assertEqual(ctx.exception.status_code, 422)
            self.assertIn("does not exist or is not a directory", ctx.exception.detail)

    def test_resolve_file_valid(self):
        """Verify file path within repository resolves successfully."""
        repo_dir = self.root_path / "my-repo"
        repo_dir.mkdir()
        file_path = repo_dir / "src" / "index.py"
        file_path.parent.mkdir()
        file_path.touch()

        resolved = self.service.resolve_file(repo_dir, "src/index.py")
        self.assertEqual(resolved, file_path.resolve())

    def test_resolve_file_traversal_blocked(self):
        """Verify file path that escapes repository raises HTTP 422."""
        repo_dir = self.root_path / "my-repo"
        repo_dir.mkdir()

        with self.assertRaises(HTTPException) as ctx:
            self.service.resolve_file(repo_dir, "../../../secret.txt")
        self.assertEqual(ctx.exception.status_code, 422)
        self.assertIn("File path escapes the project workspace", ctx.exception.detail)


if __name__ == "__main__":
    unittest.main()

