"""Unit tests for backend/agent/reviewer/reviewer.py."""
import unittest
from models.agent import TaskPlanItem, TaskStatus
from agent.reviewer.reviewer import ReviewerAgent


class TestReviewerAgent(unittest.IsolatedAsyncioTestCase):
    """Test final review outcome evaluation."""

    async def test_review_all_passed(self):
        """Verify all tasks passed results in approval reminder message."""
        reviewer = ReviewerAgent()
        tasks = [
            TaskPlanItem(task_id="t1", title="Task 1", description="desc", status=TaskStatus.PASSED),
            TaskPlanItem(task_id="t2", title="Task 2", description="desc", status=TaskStatus.PASSED),
        ]
        result = await reviewer.review(tasks)
        self.assertIn("All planned tasks passed sandbox validation", result)

    async def test_review_with_failed_task(self):
        """Verify incomplete or failed task blocks review."""
        reviewer = ReviewerAgent()
        tasks = [
            TaskPlanItem(task_id="t1", title="Task 1", description="desc", status=TaskStatus.PASSED),
            TaskPlanItem(task_id="t2", title="Task 2", description="desc", status=TaskStatus.FAILED),
        ]
        result = await reviewer.review(tasks)
        self.assertIn("Review blocked: incomplete or failed tasks", result)
        self.assertIn("Task 2", result)


if __name__ == "__main__":
    unittest.main()

