# Import datetime and timezone for ISO timestamp generation.
from datetime import datetime, timezone
import logging
import httpx
# Import database client getter to access Supabase tables.
from database import get_supabase
from models.agent import (
    AgentRunResponse, ApprovalRecord, PatchArtifact, RunStatus, TaskPlanItem, ValidationRecord,
)

logger = logging.getLogger(__name__)

# Columns added by database/migrations/002; they are dropped automatically if the schema predates it.
OPTIONAL_RUN_COLUMNS = ("owner_id", "repository_path", "review_summary", "plan_source", "error")
ACTIVE_STATUSES = (RunStatus.PLANNING.value, RunStatus.RUNNING.value, RunStatus.AWAITING_APPROVAL.value)


class RunRepository:
    """Save workflow history and state to Supabase so it remains available across server restarts."""

    def __init__(self):
        # Obtain the shared Supabase client.
        self.supabase = get_supabase()
        # Set once the database is found to predate the optional columns, so later writes skip them.
        self._legacy_schema = False

    # ----- writes -------------------------------------------------------------------------

    def _write_tolerant(self, build, row: dict):
        """Run a write; if the database lacks an optional column, retry once without those columns."""
        reduced = {key: value for key, value in row.items() if key not in OPTIONAL_RUN_COLUMNS}
        if self._legacy_schema:
            return build(reduced).execute()
        try:
            return build(row).execute()
        except httpx.HTTPStatusError as error:
            if error.response.status_code != 400 or reduced == row:
                raise
            self._legacy_schema = True
            logger.warning("agent_runs is missing optional columns; run database/migrations/002. Continuing without them.")
            return build(reduced).execute()

    def create_run(self, run: dict):
        """Insert a newly initiated agent workflow run into the `agent_runs` table."""
        self._write_tolerant(lambda row: self.supabase.table("agent_runs").insert(row), run)

    def update_run(self, run_id: str, changes: dict):
        """Update fields on an existing workflow run, recording the updated_at timestamp."""
        # Add the ISO UTC timestamp of the update before saving changed fields.
        changes["updated_at"] = datetime.now(timezone.utc).isoformat()
        self._write_tolerant(lambda row: self.supabase.table("agent_runs").update(row).eq("id", run_id), changes)

    def save_tasks(self, run_id: str, tasks: list[dict]):
        """Persist each planned task associated with this workflow run in the `tasks` table."""
        if tasks:
            self.supabase.table("tasks").insert([{**task, "agent_run_id": run_id} for task in tasks]).execute()

    def delete_tasks(self, run_id: str):
        """Remove a run's saved plan so a revised plan can replace it."""
        self.supabase.table("tasks").delete().eq("agent_run_id", run_id).execute()

    def update_task(self, run_id: str, task_id: str, status: str):
        """Persist a task's latest execution status."""
        self.supabase.table("tasks").update({"status": status}).eq("agent_run_id", run_id).eq("task_id", task_id).execute()

    def save_action(self, run_id: str, agent: str, action_type: str, result: dict):
        """Record an audit trail action event (e.g., transition, patch, validation) in `agent_actions`."""
        self.supabase.table("agent_actions").insert({
            "agent_run_id": run_id,
            "agent": agent,
            "action_type": action_type,
            "result": result,
        }).execute()

    def save_approval(self, run_id: str, approved: bool, notes: str | None, decision: str | None = None):
        """Record human-in-the-loop governance decisions in the `approvals` table."""
        row = {"agent_run_id": run_id, "approved": approved, "notes": notes, "decision": decision}
        try:
            self.supabase.table("approvals").insert(row).execute()
        except httpx.HTTPStatusError as error:
            if error.response.status_code != 400:
                raise
            # Older schemas have no `decision` column; keep the intent inside the notes instead.
            label = f"[{decision}] " if decision and decision != "approved" else ""
            self.supabase.table("approvals").insert({
                "agent_run_id": run_id, "approved": approved, "notes": f"{label}{notes or ''}".strip() or None,
            }).execute()

    def save_artifact(self, run_id: str, artifact_type: str, name: str, content: dict):
        """Store a generated artifact such as a patch or validation report."""
        self.supabase.table("artifacts").insert({
            "agent_run_id": run_id, "artifact_type": artifact_type, "name": name, "content": content,
        }).execute()

    def mark_interrupted(self) -> int:
        """After a restart, mark runs that were mid-flight as failed because their in-memory graph is gone."""
        rows = self.supabase.table("agent_runs").select("id").in_("status", ACTIVE_STATUSES).execute().data or []
        for row in rows:
            self.update_run(row["id"], {
                "status": RunStatus.FAILED.value,
                "error": "The server restarted while this run was in progress.",
            })
        return len(rows)

    # ----- reads --------------------------------------------------------------------------

    def get_run_row(self, run_id: str) -> dict | None:
        rows = self.supabase.table("agent_runs").select("*").eq("id", run_id).execute().data or []
        return rows[0] if rows else None

    def list_run_rows_for_projects(self, project_ids: list[str], limit: int = 100) -> list[dict]:
        """Return stored runs belonging to any of the given projects, newest first."""
        if not project_ids:
            return []
        return (
            self.supabase.table("agent_runs").select("*").in_("project_id", project_ids)
            .order("created_at", desc=True).limit(limit).execute().data or []
        )

    def list_actions(self, run_id: str, limit: int = 500) -> list[dict]:
        return (
            self.supabase.table("agent_actions").select("*").eq("agent_run_id", run_id)
            .order("created_at").limit(limit).execute().data or []
        )

    def list_recent_actions(self, run_ids: list[str], limit: int = 20) -> list[dict]:
        if not run_ids:
            return []
        return (
            self.supabase.table("agent_actions").select("*").in_("agent_run_id", run_ids)
            .order("created_at", desc=True).limit(limit).execute().data or []
        )

    def hydrate_run(self, row: dict, owner_id: str | None = None) -> AgentRunResponse:
        """Rebuild a run (with plan, patches, validations and approvals) from stored rows."""
        run_id = row["id"]
        tasks_rows = self.supabase.table("tasks").select("*").eq("agent_run_id", run_id).execute().data or []
        tasks = []
        for item in tasks_rows:
            try:
                # Null columns are dropped so the model's own defaults apply.
                tasks.append(TaskPlanItem.model_validate({key: item[key] for key in TaskPlanItem.model_fields if item.get(key) is not None}))
            except Exception:
                logger.warning("Skipping unreadable stored task for run %s", run_id)
        try:
            status = RunStatus(row.get("status"))
        except ValueError:
            status = RunStatus.FAILED

        patches: list[PatchArtifact] = []
        validations: list[ValidationRecord] = []
        try:
            for artifact in self.supabase.table("artifacts").select("*").eq("agent_run_id", run_id).order("created_at").execute().data or []:
                content = artifact.get("content") or {}
                if artifact.get("artifact_type") == "patch":
                    patches.append(PatchArtifact.model_validate(content))
                elif artifact.get("artifact_type") == "validation":
                    validations.append(ValidationRecord.model_validate(content))
        except Exception:
            logger.warning("Could not load artifacts for run %s", run_id)

        approvals: list[ApprovalRecord] = []
        try:
            for item in self.supabase.table("approvals").select("*").eq("agent_run_id", run_id).order("created_at").execute().data or []:
                decision = item.get("decision") or ("approved" if item.get("approved") else "rejected")
                approvals.append(ApprovalRecord(approved=bool(item.get("approved")), decision=decision,
                                                notes=item.get("notes"), created_at=item.get("created_at") or datetime.now(timezone.utc)))
        except Exception:
            logger.warning("Could not load approvals for run %s", run_id)

        return AgentRunResponse(
            id=run_id,
            status=status,
            current_agent=row.get("current_agent") or "orchestrator",
            repository_path=row.get("repository_path"),
            project_id=row.get("project_id"),
            owner_id=owner_id or row.get("owner_id"),
            requirement=row.get("requirement"),
            current_task_id=row.get("current_task_id"),
            retry_count=row.get("retry_count") or 0,
            approval_state=row.get("approval_state") or "pending",
            tasks=tasks,
            review_summary=row.get("review_summary"),
            plan_source=row.get("plan_source"),
            error=row.get("error"),
            patches=patches,
            validations=validations,
            approvals=approvals,
            created_at=row.get("created_at") or datetime.now(timezone.utc),
            updated_at=row.get("updated_at") or datetime.now(timezone.utc),
        )
