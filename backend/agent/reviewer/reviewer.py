# Import the data shape representing individual planned tasks.
from models.agent import TaskPlanItem


class ReviewerAgent:
    """Evaluate overall execution outcomes after all planned tasks finish and provide a release summary."""

    async def review(self, tasks: list[TaskPlanItem]) -> str:
        """Examine task completion states to ensure all acceptance criteria were satisfied."""
        # Find any tasks that failed validation or remain incomplete.
        failed = [task.title for task in tasks if task.status.value != "passed"]

        # If any tasks failed, block release and return a warning summary.
        if failed:
            return f"Review blocked: incomplete or failed tasks: {', '.join(failed)}."

        # If all tasks passed sandbox validation, confirm success while noting human approval is required for release.
        return "All planned tasks passed sandbox validation. Human approval remains required before release."
