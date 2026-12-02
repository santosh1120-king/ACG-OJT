import asyncio
from collections import defaultdict
from models.agent import AgentEvent

# Slow browsers must not make the server hold unlimited events in memory.
MAX_QUEUE_SIZE = 500


def owner_channel(owner_id: str) -> str:
    """Name of the channel that carries every event for one user's runs (used by the dashboard)."""
    return f"owner:{owner_id}"


class EventBroker:
    """Keep a list of browser listeners for each run and deliver live updates to them."""
    def __init__(self):
        self._subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)

    @staticmethod
    def _offer(queue: asyncio.Queue, event: AgentEvent):
        """Add an event to a listener queue, discarding the oldest event if the listener is too slow."""
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:
            try:
                queue.get_nowait()
            except asyncio.QueueEmpty:
                pass
            queue.put_nowait(event)

    async def publish(self, event: AgentEvent, owner_id: str | None = None):
        # Put the same event into every queue listening to this run.
        for queue in list(self._subscribers.get(event.run_id, ())):
            self._offer(queue, event)
        # Also notify dashboard listeners that follow every run owned by this user.
        if owner_id:
            for queue in list(self._subscribers.get(owner_channel(owner_id), ())):
                self._offer(queue, event)

    def subscribe(self, run_id: str) -> asyncio.Queue:
        # Create a private waiting line for one browser connection.
        queue: asyncio.Queue = asyncio.Queue(maxsize=MAX_QUEUE_SIZE)
        self._subscribers[run_id].add(queue)
        return queue

    def unsubscribe(self, run_id: str, queue: asyncio.Queue):
        self._subscribers[run_id].discard(queue)
        # Forget channels nobody listens to so the table does not grow forever.
        if not self._subscribers[run_id]:
            del self._subscribers[run_id]


event_broker = EventBroker()
