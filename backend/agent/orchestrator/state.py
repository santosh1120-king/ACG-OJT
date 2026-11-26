# Import the data model representing active agent run states.
from models.agent import AgentRunResponse


class RunStore:
    """In-memory cache holding active workflow runs for fast API lookups and WebSocket queries."""

    def __init__(self):
        # Dictionary mapping run_id UUID string to AgentRunResponse objects.
        self.runs: dict[str, AgentRunResponse] = {}

    def get(self, run_id: str) -> AgentRunResponse | None:
        """Retrieve an active run by its ID, or None if not found in memory."""
        return self.runs.get(run_id)

    def put(self, run: AgentRunResponse):
        """Store or update a run in the active memory cache."""
        self.runs[run.id] = run


# Export a single shared memory store instance.
run_store = RunStore()
