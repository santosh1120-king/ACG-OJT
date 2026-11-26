# Import datetime and timezone for ISO timestamp generation.
from datetime import datetime, timezone
# Import database client getter to access Supabase tables.
from database import get_supabase


class RunRepository:
    """Save workflow history and state to Supabase so it remains available across server restarts."""

    def __init__(self):
        # Obtain the shared Supabase client.
        self.supabase = get_supabase()

    def create_run(self, run: dict):
        """Insert a newly initiated agent workflow run into the `agent_runs` table."""
        self.supabase.table("agent_runs").insert(run).execute()

    def update_run(self, run_id: str, changes: dict):
        """Update fields on an existing workflow run, recording the updated_at timestamp."""
        # Add the ISO UTC timestamp of the update before saving changed fields.
        changes["updated_at"] = datetime.now(timezone.utc).isoformat()
        self.supabase.table("agent_runs").update(changes).eq("id", run_id).execute()

    def save_tasks(self, run_id: str, tasks: list[dict]):
        """Persist each planned task associated with this workflow run in the `tasks` table."""
        for task in tasks:
            self.supabase.table("tasks").insert({**task, "agent_run_id": run_id}).execute()

    def save_action(self, run_id: str, agent: str, action_type: str, result: dict):
        """Record an audit trail action event (e.g., transition, patch, validation) in `agent_actions`."""
        self.supabase.table("agent_actions").insert({
            "agent_run_id": run_id,
            "agent": agent,
            "action_type": action_type,
            "result": result,
        }).execute()

    def save_approval(self, run_id: str, approved: bool, notes: str | None):
        """Record human-in-the-loop governance decisions in the `approvals` table."""
        self.supabase.table("approvals").insert({
            "agent_run_id": run_id,
            "approved": approved,
            "notes": notes,
        }).execute()
