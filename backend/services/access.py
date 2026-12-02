"""Ownership checks shared by every route, so one user can never read or change another user's data."""
import logging
from pathlib import Path
from fastapi import HTTPException, status
from database import describe_db_error, get_supabase
from agent.memory.context_manager import RunRepository
from agent.orchestrator.state import run_store
from models.agent import AgentRunResponse
from services.workspace import workspace_service

logger = logging.getLogger(__name__)


def user_id(user: dict) -> str:
    """Return the database id of the signed-in user."""
    return str(user.get("id") or user.get("sub") or "")


def db_unavailable(error: Exception) -> HTTPException:
    """Convert a database failure into a clear 503 without leaking internals."""
    logger.warning("Database error: %s", error)
    return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=describe_db_error(error))


def list_owned_projects(user: dict) -> list[dict]:
    """Return every project owned by the user."""
    try:
        return get_supabase().table("projects").select("*").eq("owner_id", user_id(user)).order("created_at", desc=True).execute().data or []
    except Exception as error:
        raise db_unavailable(error) from error


def get_owned_project(project_id: str, user: dict) -> dict:
    """Return a project row if the user owns it; otherwise answer 404 so project ids are not revealed."""
    try:
        rows = get_supabase().table("projects").select("*").eq("id", project_id).eq("owner_id", user_id(user)).execute().data or []
    except Exception as error:
        raise db_unavailable(error) from error
    if not rows:
        raise HTTPException(status_code=404, detail="Project not found")
    return rows[0]


def project_repository(project: dict) -> Path:
    """Resolve a stored project's repository, re-checking it is still inside the workspace root."""
    return workspace_service.resolve_repository(project.get("repository_path") or "")


def assert_repository_available(repository: Path, user: dict, exclude_project_id: str | None = None) -> None:
    """Reject a repository folder that overlaps a project owned by someone else."""
    try:
        rows = get_supabase().table("projects").select("id,owner_id,repository_path").execute().data or []
    except Exception as error:
        raise db_unavailable(error) from error
    for row in rows:
        if row.get("id") == exclude_project_id or row.get("owner_id") == user_id(user) or not row.get("repository_path"):
            continue
        other = Path(row["repository_path"]).expanduser().resolve()
        if repository == other or repository in other.parents or other in repository.parents:
            raise HTTPException(status_code=409, detail="That repository folder is already used by another account.")


def get_owned_run(run_id: str, user: dict) -> AgentRunResponse:
    """Return a run (from memory, else from stored history) only if the user owns it."""
    uid = user_id(user)
    run = run_store.get(run_id)
    if run is not None:
        if run.owner_id and run.owner_id == uid:
            return run
        raise HTTPException(status_code=404, detail="Agent run not found")

    # Not in memory (for example after a restart): rebuild it from storage if the user owns its project.
    try:
        repository = RunRepository()
        row = repository.get_run_row(run_id)
        if not row:
            raise HTTPException(status_code=404, detail="Agent run not found")
        owner = row.get("owner_id")
        if not owner and row.get("project_id"):
            owner = next((p["owner_id"] for p in get_supabase().table("projects").select("owner_id").eq("id", row["project_id"]).execute().data or []), None)
        if owner != uid:
            raise HTTPException(status_code=404, detail="Agent run not found")
        return repository.hydrate_run(row, owner_id=owner)
    except HTTPException:
        raise
    except Exception as error:
        raise db_unavailable(error) from error
