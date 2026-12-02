"""Project management: create, list, view, edit and delete the projects a user owns."""
import logging
from fastapi import APIRouter, Depends, HTTPException
from agent.orchestrator.state import run_store
from database import get_supabase
from models.agent import ProjectCreateRequest, ProjectUpdateRequest, RunStatus
from services.access import (
    assert_repository_available, db_unavailable, get_owned_project, list_owned_projects, user_id,
)
from services.jwt import get_current_user
from services.runs import ACTIVE, list_run_summaries
from services.workspace import workspace_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _with_stats(projects: list[dict], runs: list[dict]) -> list[dict]:
    """Attach run counts and the latest run status to each project, using real run history."""
    enriched = []
    for project in projects:
        project_runs = [run for run in runs if run["project_id"] == project["id"]]
        enriched.append({
            **project,
            "run_count": len(project_runs),
            "active_runs": sum(1 for run in project_runs if run["status"] in ACTIVE),
            "last_run_status": project_runs[0]["status"] if project_runs else None,
            "last_run_at": project_runs[0]["created_at"] if project_runs else None,
        })
    return enriched


@router.get("")
def list_projects(current_user: dict = Depends(get_current_user)):
    """Return every project the signed-in user owns, with real run statistics."""
    projects = list_owned_projects(current_user)
    try:
        runs = list_run_summaries(current_user, limit=200, projects=projects)
    except HTTPException:
        raise
    except Exception:
        runs = []
    return _with_stats(projects, runs)


@router.post("", status_code=201)
def create_project(payload: ProjectCreateRequest, current_user: dict = Depends(get_current_user)):
    """Create a project, checking that its repository folder is valid and not used by another account."""
    repository = workspace_service.resolve_repository(payload.repository_path)
    assert_repository_available(repository, current_user)
    row = {
        "name": payload.name.strip(),
        "description": payload.description,
        "repository_path": str(repository),
        "owner_id": user_id(current_user),
    }
    try:
        created = get_supabase().table("projects").insert(row).execute().data
    except Exception as error:
        raise db_unavailable(error) from error
    return created[0] if created else row


@router.get("/{project_id}")
def get_project(project_id: str, current_user: dict = Depends(get_current_user)):
    """Return one project the user owns."""
    project = get_owned_project(project_id, current_user)
    try:
        runs = list_run_summaries(current_user, limit=200, projects=[project])
    except Exception:
        runs = []
    return _with_stats([project], runs)[0]


@router.put("/{project_id}")
def update_project(project_id: str, payload: ProjectUpdateRequest, current_user: dict = Depends(get_current_user)):
    """Edit a project's name, description or repository folder."""
    project = get_owned_project(project_id, current_user)
    changes = {key: value for key, value in payload.model_dump(exclude_unset=True).items() if value is not None}
    if "name" in changes:
        changes["name"] = changes["name"].strip()
    if "repository_path" in changes:
        if any(run.project_id == project_id and run.status.value in ACTIVE for run in run_store.list_for_owner(user_id(current_user))):
            raise HTTPException(status_code=409, detail="Finish or stop the active run before changing the repository.")
        repository = workspace_service.resolve_repository(changes["repository_path"])
        assert_repository_available(repository, current_user, exclude_project_id=project_id)
        changes["repository_path"] = str(repository)
    if not changes:
        return project
    try:
        updated = get_supabase().table("projects").update(changes).eq("id", project_id).eq("owner_id", user_id(current_user)).execute().data
    except Exception as error:
        raise db_unavailable(error) from error
    return updated[0] if updated else {**project, **changes}


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str, current_user: dict = Depends(get_current_user)):
    """Delete a project and its stored history. Files on disk are never touched."""
    get_owned_project(project_id, current_user)
    uid = user_id(current_user)
    owned = [run for run in run_store.list_for_owner(uid) if run.project_id == project_id]
    if any(run.status in {RunStatus.PLANNING, RunStatus.RUNNING} for run in owned):
        raise HTTPException(status_code=409, detail="A run is still in progress for this project.")
    try:
        supabase = get_supabase()
        # Remove stored runs explicitly (their tasks, actions, approvals and artifacts cascade), then the project.
        supabase.table("agent_runs").delete().eq("project_id", project_id).execute()
        supabase.table("projects").delete().eq("id", project_id).eq("owner_id", uid).execute()
    except Exception as error:
        raise db_unavailable(error) from error
    for run in owned:
        run_store.runs.pop(run.id, None)
        run_store.events.pop(run.id, None)
