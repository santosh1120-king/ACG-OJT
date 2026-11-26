# Import the data structure representing validation execution results.
from models.agent import ValidationResult


class DebuggerAgent:
    """Analyze failed command output to diagnose errors and suggest corrective patches."""

    async def diagnose(self, validation: ValidationResult) -> dict:
        """Inspect validation failures (commands that had a non-zero exit code) and compile diagnostics."""
        # Filter the validation command results to isolate only the commands that failed.
        failures = [result for result in validation.results if result.exit_code != 0]

        # Return a structured diagnosis dictionary containing summary guidance and failed command logs.
        return {
            "summary": "Review the failed sandbox command output and apply a minimal corrective patch.",
            "failures": [
                {
                    "command": item.command,
                    "stderr": item.stderr,
                    "stdout": item.stdout,
                    "exit_code": item.exit_code,
                }
                for item in failures
            ],
        }
