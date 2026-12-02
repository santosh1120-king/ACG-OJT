# Import the data shapes representing planned tasks and prepared patches.
from models.agent import PatchArtifact, TaskPlanItem


class ReviewerAgent:
    """Evaluate overall execution outcomes after all planned tasks finish and provide a release summary."""

    async def review(self, tasks: list[TaskPlanItem], patches: list[PatchArtifact] | None = None, retries: int = 0) -> str:
        """Examine task completion states to ensure all acceptance criteria were satisfied."""
        # Find any tasks that failed validation or remain incomplete.
        failed = [task.title for task in tasks if task.status.value != "passed"]

        # If any tasks failed, block release and return a warning summary.
        if failed:
            return f"Review blocked: incomplete or failed tasks: {', '.join(failed)}."

        # Count the distinct files that ended up changed by successfully applied patches.
        changed = {path for patch in (patches or []) if patch.applied for path in patch.modified_files}
        detail = f" {len(changed)} file(s) changed" if changed else " No applied file changes were recorded"
        retry_note = f" after {retries} retry attempt(s)" if retries else ""
        # If all tasks passed sandbox validation, confirm success while noting human approval is required for release.
        return (
            f"All planned tasks passed sandbox validation ({len(tasks)}/{len(tasks)}){retry_note}.{detail}. "
            "Human review of the changes remains required before release."
        )
