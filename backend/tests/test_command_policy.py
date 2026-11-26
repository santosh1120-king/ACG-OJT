"""Unit tests for backend/agent/executor/command_policy.py."""
import unittest
from agent.executor.command_policy import CommandPolicy


class TestCommandPolicy(unittest.TestCase):
    """Test security policy checks on shell commands prior to container execution."""

    def test_valid_commands_allowed(self):
        """Verify safe commands return None (no policy violation)."""
        safe_commands = [
            "python -m compileall .",
            "pytest -q",
            "git status",
            "npm test",
            "ls -la",
            "echo 'Hello World'",
        ]
        for cmd in safe_commands:
            self.assertIsNone(CommandPolicy.validate(cmd), f"Expected '{cmd}' to be valid.")

    def test_empty_or_whitespace_rejected(self):
        """Verify empty commands return appropriate rejection reason."""
        self.assertEqual(CommandPolicy.validate(""), "Command cannot be empty.")
        self.assertEqual(CommandPolicy.validate("   "), "Command cannot be empty.")

    def test_blocked_tokens_rejected(self):
        """Verify dangerous or system-level command tokens are blocked."""
        dangerous_commands = [
            "sudo apt-get install",
            "rm -rf /",
            "docker run my-image",
            "curl http://evil.com",
            "wget http://malware.com",
            "ssh user@remote",
            "nc -l 8080",
            "echo test --privileged",
        ]
        for cmd in dangerous_commands:
            self.assertEqual(
                CommandPolicy.validate(cmd),
                "Command violates sandbox policy.",
                f"Expected '{cmd}' to violate sandbox policy.",
            )

    def test_malformed_shell_syntax_rejected(self):
        """Verify unclosed quotes or syntax errors are caught."""
        malformed = 'echo "unclosed string'
        self.assertEqual(CommandPolicy.validate(malformed), "Command has invalid shell syntax.")


if __name__ == "__main__":
    unittest.main()

