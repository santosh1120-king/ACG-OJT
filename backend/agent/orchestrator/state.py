# Import the data models representing active runs and their live events.
from models.agent import AgentEvent, AgentRunResponse, RunStatus

# Bounds that keep a long-lived server from accumulating unlimited history in memory.
MAX_EVENTS_PER_RUN = 1000
MAX_RUNS_IN_MEMORY = 200
TERMINAL_STATUSES = {RunStatus.COMPLETED, RunStatus.FAILED, RunStatus.STOPPED, RunStatus.CANCELLED}


class RunStore:
    """In-memory cache holding active workflow runs for fast API lookups and WebSocket queries."""

    def __init__(self):
        # Dictionary mapping run_id UUID string to AgentRunResponse objects.
        self.runs: dict[str, AgentRunResponse] = {}
        # Recent live events per run, replayed to a browser that opens a run after it started.
        self.events: dict[str, list[AgentEvent]] = {}

    def get(self, run_id: str) -> AgentRunResponse | None:
        """Retrieve an active run by its ID, or None if not found in memory."""
        return self.runs.get(run_id)

    def put(self, run: AgentRunResponse):
        """Store or update a run in the active memory cache."""
        self.runs[run.id] = run
        self._prune()

    def list_for_owner(self, owner_id: str) -> list[AgentRunResponse]:
        """Return the in-memory runs that belong to one user, newest first."""
        owned = [run for run in self.runs.values() if run.owner_id == owner_id]
        return sorted(owned, key=lambda run: run.created_at, reverse=True)

    def add_event(self, event: AgentEvent):
        """Remember an event so it can be replayed to browsers that connect later."""
        history = self.events.setdefault(event.run_id, [])
        history.append(event)
        if len(history) > MAX_EVENTS_PER_RUN:
            del history[: len(history) - MAX_EVENTS_PER_RUN]

    def get_events(self, run_id: str) -> list[AgentEvent]:
        """Return the remembered events for a run, oldest first."""
        return list(self.events.get(run_id, []))

    def _prune(self):
        """Drop the oldest finished runs once too many are cached; unfinished runs are always kept."""
        overflow = len(self.runs) - MAX_RUNS_IN_MEMORY
        if overflow <= 0:
            return
        finished = sorted(
            (run for run in self.runs.values() if run.status in TERMINAL_STATUSES),
            key=lambda run: run.updated_at,
        )
        for run in finished[:overflow]:
            self.runs.pop(run.id, None)
            self.events.pop(run.id, None)


# Export a single shared memory store instance.
run_store = RunStore()
