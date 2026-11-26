"""Unit tests for backend/agent/common/events.py."""
import unittest
import asyncio
from models.agent import AgentEvent
from agent.common.events import EventBroker


class TestEventBroker(unittest.IsolatedAsyncioTestCase):
    """Test pub/sub event broker for live WebSocket notifications."""

    async def test_subscribe_and_publish(self):
        """Verify published events are delivered to active subscriber queues."""
        broker = EventBroker()
        queue = broker.subscribe("run-123")

        event = AgentEvent(
            run_id="run-123",
            event_type="test_event",
            agent="orchestrator",
            message="Test message",
        )

        await broker.publish(event)
        received = await asyncio.wait_for(queue.get(), timeout=1.0)
        self.assertEqual(received.run_id, "run-123")
        self.assertEqual(received.message, "Test message")

    async def test_unsubscribe_removes_queue(self):
        """Verify unsubscribed queues no longer receive published events."""
        broker = EventBroker()
        queue = broker.subscribe("run-456")
        broker.unsubscribe("run-456", queue)

        event = AgentEvent(
            run_id="run-456",
            event_type="ignored",
            agent="orchestrator",
            message="Should not receive",
        )

        await broker.publish(event)
        self.assertTrue(queue.empty())


if __name__ == "__main__":
    unittest.main()

