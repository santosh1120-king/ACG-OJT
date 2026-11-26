# Import shlex for safely parsing shell command strings into arguments.
import shlex


class CommandPolicy:
    """Reject command text that is empty, malformed, or clearly unsafe for this sandbox environment."""

    # Explicit list of forbidden commands and tokens to prevent privilege escalation or system damage.
    blocked_tokens = {"rm -rf", "sudo", "--privileged", "docker", "curl", "wget", "nc ", "ssh "}

    @classmethod
    def validate(cls, command: str) -> str | None:
        """Validate command string against security rules; returns error string if rejected, or None if valid."""
        # Clean up whitespace and normalize to lowercase for inspection.
        normalized = command.lower().strip()

        # Disallow empty commands.
        if not normalized:
            return "Command cannot be empty."

        # Check for blocked tokens that violate isolation principles.
        if any(token in normalized for token in cls.blocked_tokens):
            return "Command violates sandbox policy."

        # Verify shell syntax by attempting to tokenize with shlex.
        try:
            shlex.split(command)
        except ValueError:
            return "Command has invalid shell syntax."

        # Command passed policy checks.
        return None
