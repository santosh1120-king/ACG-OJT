# Import re for word-boundary matching, so "async" is not mistaken for "nc".
import re
# Import shlex for safely parsing shell command strings into arguments.
import shlex


class CommandPolicy:
    """Reject command text that is empty, malformed, or clearly unsafe for this sandbox environment.

    This is a first line of defence only. The real isolation boundary is the Docker container
    (no network, dropped capabilities, resource limits, only the project folder mounted).
    """

    # Kept for backwards compatibility with code that inspects the simple token list.
    blocked_tokens = {"rm -rf", "sudo", "--privileged", "docker", "curl", "wget", "nc ", "ssh "}

    # Word-boundary patterns for commands that break isolation or can damage the host or repository.
    _blocked_patterns = [
        re.compile(pattern)
        for pattern in (
            r"\brm\s+(-[a-z]*\s+)*-[a-z]*r[a-z]*f|\brm\s+(-[a-z]*\s+)*-[a-z]*f[a-z]*r|\brm\s+(-[a-z]+\s+)*--recursive",
            r"\bsudo\b", r"\bsu\s", r"--privileged", r"\bdocker\b", r"\bpodman\b",
            r"\bcurl\b", r"\bwget\b", r"\bnc\s", r"\bncat\b", r"\bnetcat\b", r"\bssh\b", r"\bscp\b", r"\btelnet\b",
            r"\bmkfs", r"\bdd\s+if=", r":\(\)\s*\{", r"\bshutdown\b", r"\breboot\b", r"\bchown\s+-r\s+/",
            r"\bchmod\s+-r\s+\S+\s+/(\s|$)", r"\bgit\s+push\b", r"\bgit\s+remote\b", r"\bpip\d?\s+install\s+.*(https?|git\+)",
            r">\s*/dev/sd", r"/proc/sys", r"\bmount\b", r"\bkill\s+-9\s+-1\b",
        )
    ]

    # Matches `rm` followed by its option words, so flags split across tokens (`rm -r -f x`) are all seen.
    _rm_options = re.compile(r"(?<![a-z0-9_-])rm((?:\s+-[^\s]*)+)")

    @classmethod
    def _recursive_rm(cls, normalized: str) -> bool:
        """True when any `rm` in the command is recursive (-r, -R, -rf, -fr, --recursive...)."""
        for match in cls._rm_options.finditer(normalized):
            for option in match.group(1).split():
                if option == "--recursive" or (not option.startswith("--") and "r" in option):
                    return True
        return False

    @classmethod
    def validate(cls, command: str) -> str | None:
        """Validate command string against security rules; returns error string if rejected, or None if valid."""
        # Clean up whitespace and normalize to lowercase for inspection.
        normalized = command.lower().strip()

        # Disallow empty commands.
        if not normalized:
            return "Command cannot be empty."

        # Disallow extremely long commands, which are never legitimate validation steps.
        if len(normalized) > 2000:
            return "Command is too long."

        # Check for patterns that violate isolation principles.
        if cls._recursive_rm(normalized) or any(pattern.search(normalized) for pattern in cls._blocked_patterns):
            return "Command violates sandbox policy."

        # Verify shell syntax by attempting to tokenize with shlex.
        try:
            shlex.split(command)
        except ValueError:
            return "Command has invalid shell syntax."

        # Command passed policy checks.
        return None
