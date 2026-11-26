"""Unit tests for backend/config.py."""
import unittest
from pathlib import Path
from config import Settings, settings


class TestConfig(unittest.TestCase):
    """Test configuration settings model and helper methods."""

    def test_default_settings_instantiation(self):
        """Verify settings object is created with expected defaults."""
        self.assertIsInstance(settings, Settings)
        self.assertEqual(settings.jwt_algorithm, "HS256")
        self.assertGreater(settings.access_token_expire_minutes, 0)
        self.assertEqual(settings.openai_model, "gpt-4o-mini")
        self.assertEqual(Settings.model_fields["gemini_model"].default, "gemini-3.8-flash")
        self.assertGreater(settings.agent_max_retries, 0)
        self.assertGreater(settings.agent_command_timeout_seconds, 0)

    def test_workspace_root_path_returns_resolved_path(self):
        """Verify workspace_root_path resolves to an absolute Path instance."""
        custom_settings = Settings(agent_workspace_root="./")
        resolved = custom_settings.workspace_root_path()
        self.assertIsInstance(resolved, Path)
        self.assertTrue(resolved.is_absolute())


if __name__ == "__main__":
    unittest.main()
