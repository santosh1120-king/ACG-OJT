"""Read-side helpers that combine live in-memory runs with stored history, always scoped to one user."""
import logging
from datetime import datetime, timezone
from fastapi import HTTPException
from agent.memory.context_manager import RunRepository
from agent.orchestrator.state import run_store
from models.agent import AgentRunResponse, RunStatus
from services.access import list_owned_projects, user_id

logger = logging.getLogger(__name__)


def _parse_time(value) -> datetime:
    """Turn a stored ISO timestamp (or datetime) into an aware datetime for sorting."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return datetime.fromtimestamp(0, tz=timezone.utc)


def summarize_run(run: AgentRunResponse, project_names: dict[str, str]) -> dict:
    """Compact, list-friendly view of an in-memory run."""
    return {
        "id": run.id,
        "project_id": run.project_id,
        "project_name": project_names.get(run.project_id or "", None),
        "repository_path": run.repository_path,
        "status": run.status.value,
        "current_agent": run.current_agent,
        "requirement": (run.requirement or "")[:300],
        "retry_count": run.retry_count,
        "approval_state": run.approval_state,
        "tasks_total": len(run.tasks),
        "tasks_passed": sum(1 for task in run.tasks if task.status.value == "passed"),
        "plan_source": run.plan_source,
        "error": run.error,
        "review_summary": run.review_summary,
        "created_at": run.created_at.isoformat(),
        "updated_at": run.updated_at.isoformat(),
    }


def _summarize_row(row: dict, project_names: dict[str, str], counts: dict[str, tuple[int, int]]) -> dict:
    total, passed = counts.get(row["id"], (0, 0))
    return {
        "id": row["id"],
        "project_id": row.get("project_id"),
        "project_name": project_names.get(row.get("project_id") or "", None),
        "repository_path": row.get("repository_path"),
        "status": row.get("status"),
        "current_agent": row.get("current_agent"),
        "requirement": (row.get("requirement") or "")[:300],
        "retry_count": row.get("retry_count") or 0,
        "approval_state": row.get("approval_state"),
        "tasks_total": total,
        "tasks_passed": passed,
        "plan_source": row.get("plan_source"),
        "error": row.get("error"),
        "review_summary": row.get("review_summary"),
        "created_at": str(row.get("created_at")),
        "updated_at": str(row.get("updated_at")),
    }


def list_run_summaries(user: dict, project_id: str | None = None, limit: int = 100, projects: list[dict] | None = None) -> list[dict]:
    """Return the user's runs (live and stored), newest first, optionally limited to one project."""
    projects = projects if projects is not None else list_owned_projects(user)
    names = {project["id"]: project["name"] for project in projects}
    if project_id and project_id not in names:
        raise HTTPException(status_code=404, detail="Project not found")
    project_ids = [project_id] if project_id else list(names)

    summaries: dict[str, dict] = {}
    for run in run_store.list_for_owner(user_id(user)):
        if project_id and run.project_id != project_id:
            continue
        summaries[run.id] = summarize_run(run, names)

    try:
        repository = RunRepository()
        rows = [row for row in repository.list_run_rows_for_projects(project_ids, limit) if row["id"] not in summaries]
        counts: dict[str, tuple[int, int]] = {}
        if rows:
            task_rows = repository.supabase.table("tasks").select("agent_run_id,status").in_("agent_run_id", [row["id"] for row in rows]).execute().data or []
            for item in task_rows:
                total, passed = counts.get(item["agent_run_id"], (0, 0))
                counts[item["agent_run_id"]] = (total + 1, passed + (1 if item.get("status") == "passed" else 0))
        for row in rows:
            summaries[row["id"]] = _summarize_row(row, names, counts)
    except Exception as error:
        # Stored history is a bonus; live runs are still returned when storage is unavailable.
        logger.warning("Could not load stored run history: %s", error)

    ordered = sorted(summaries.values(), key=lambda item: _parse_time(item["created_at"]), reverse=True)
    return ordered[:limit]


ACTIVE = {RunStatus.PLANNING.value, RunStatus.RUNNING.value, RunStatus.AWAITING_APPROVAL.value}


def recent_activity(user: dict, limit: int = 20) -> list[dict]:
    """Recent workflow events across the user's runs, newest first."""
    uid = user_id(user)
    items: list[dict] = []
    memory_ids = set()
    for run in run_store.list_for_owner(uid):
        memory_ids.add(run.id)
        for event in run_store.get_events(run.id)[-limit:]:
            items.append({"id": event.id, "run_id": run.id, "project_id": run.project_id, "agent": event.agent,
                          "event_type": event.event_type, "message": event.message,
                          "created_at": event.created_at.isoformat()})
    try:
        repository = RunRepository()
        projects = list_owned_projects(user)
        rows = repository.list_run_rows_for_projects([project["id"] for project in projects], 50)
        stored_ids = [row["id"] for row in rows if row["id"] not in memory_ids]
        project_of = {row["id"]: row.get("project_id") for row in rows}
        for action in repository.list_recent_actions(stored_ids, limit):
            result = action.get("result") or {}
            items.append({"id": action.get("id"), "run_id": action.get("agent_run_id"),
                          "project_id": project_of.get(action.get("agent_run_id")), "agent": action.get("agent"),
                          "event_type": result.get("event_type") or action.get("action_type"),
                          "message": result.get("message") or action.get("action_type"),
                          "created_at": str(action.get("created_at"))})
    except Exception as error:
        logger.warning("Could not load stored activity: %s", error)
    items.sort(key=lambda item: _parse_time(item["created_at"]), reverse=True)
    return items[:limit]
