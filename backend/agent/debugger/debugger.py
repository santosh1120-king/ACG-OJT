# Import the data structure representing validation execution results.
from models.agent import ValidationResult

# Exit codes the executor uses for failures that a code change cannot fix.
EXIT_DOCKER_UNAVAILABLE = 127
EXIT_POLICY_REJECTED = 126


class DebuggerAgent:
    """Analyze failed command output, classify the failure, and prepare feedback for the next coding attempt."""

    async def diagnose(self, validation: ValidationResult, patch_error: str = "", fatal_reason: str = "") -> dict:
        """Inspect validation failures (commands that had a non-zero exit code) and compile diagnostics."""
        # Filter the validation command results to isolate only the commands that failed.
        failures = [result for result in validation.results if result.exit_code != 0]

        # Decide whether another coding attempt could plausibly help.
        if fatal_reason:
            category, retryable = "configuration", False
            summary = fatal_reason
        elif any(item.exit_code == EXIT_DOCKER_UNAVAILABLE for item in failures):
            category, retryable = "sandbox_unavailable", False
            summary = "The Docker sandbox is unavailable, so the change cannot be validated. Start Docker and build the sandbox image."
        elif any(item.timed_out for item in failures):
            category, retryable = "timeout", True
            summary = "A validation command timed out; the change may contain an infinite loop or very slow code."
        elif any(item.exit_code == EXIT_POLICY_REJECTED for item in failures):
            category, retryable = "policy_rejected", False
            summary = "A validation command was rejected by the sandbox command policy."
        elif patch_error:
            category, retryable = "patch_failed", True
            summary = "The generated patch could not be applied to the repository."
        else:
            category, retryable = "test_failure", True
            summary = "Validation commands failed; review the output and apply a minimal corrective patch."

        # Return a structured diagnosis dictionary containing summary guidance and failed command logs.
        return {
            "category": category,
            "retryable": retryable,
            "summary": summary,
            "patch_error": patch_error,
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

    @staticmethod
    def feedback_for_coder(diagnosis: dict) -> str:
        """Condense a diagnosis into the text the coder reads before trying again."""
        parts = [diagnosis.get("summary", "")]
        if diagnosis.get("patch_error"):
            parts.append(f"git apply error:\n{diagnosis['patch_error']}")
        for failure in diagnosis.get("failures", []):
            output = (failure.get("stderr") or "") + (failure.get("stdout") or "")
            parts.append(f"$ {failure['command']}  (exit {failure['exit_code']})\n{output[-2500:]}")
        return "\n\n".join(part for part in parts if part)
