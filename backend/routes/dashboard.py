import asyncio
import logging
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from agent.common.events import event_broker, owner_channel
from agent.orchestrator.state import run_store
from models.agent import RunStatus
from services.access import list_owned_projects, user_id
from services.jwt import decode_token, get_current_user
from services.runs import ACTIVE, list_run_summaries, recent_activity, summarize_run
from services.streaming import pump_events

logger = logging.getLogger(__name__)

# Dashboard endpoints share the `/api` prefix.
router = APIRouter(prefix="/api", tags=["dashboard"])

HEARTBEAT_SECONDS = 25


def _project_names(user: dict) -> dict[str, str]:
    return {project["id"]: project["name"] for project in list_owned_projects(user)}


@router.get("/dashboard/summary")
def get_summary(current_user: dict = Depends(get_current_user)):
    """Aggregate real numbers for the dashboard's metric cards."""
    projects = list_owned_projects(current_user)
    runs = list_run_summaries(current_user, limit=200, projects=projects)
    return {
        "projects": len(projects),
        "runs_total": len(runs),
        "active_runs": sum(1 for run in runs if run["status"] in ACTIVE),
        "awaiting_approval": sum(1 for run in runs if run["status"] == RunStatus.AWAITING_APPROVAL.value),
        "completed_runs": sum(1 for run in runs if run["status"] == RunStatus.COMPLETED.value),
        "failed_runs": sum(1 for run in runs if run["status"] == RunStatus.FAILED.value),
        "tasks_total": sum(run["tasks_total"] for run in runs),
        "tasks_completed": sum(run["tasks_passed"] for run in runs),
        "retries": sum(run["retry_count"] for run in runs),
    }


@router.get("/runs/active")
def get_active_runs(current_user: dict = Depends(get_current_user)):
    """The signed-in user's runs that are currently planning, running or waiting for approval."""
    names = _project_names(current_user)
    active = []
    for run in run_store.list_for_owner(user_id(current_user)):
        if run.status.value in ACTIVE:
            active.append({
                **summarize_run(run, names),
                "current_task_id": run.current_task_id,
                "tasks": [task.model_dump(mode="json") for task in run.tasks],
            })
    return active


@router.get("/approvals/pending")
def get_pending_approvals(current_user: dict = Depends(get_current_user)):
    """Plans waiting for the signed-in user's decision."""
    names = _project_names(current_user)
    pending = []
    for run in run_store.list_for_owner(user_id(current_user)):
        if run.status == RunStatus.AWAITING_APPROVAL:
            pending.append({
                **summarize_run(run, names),
                "tasks": [task.model_dump(mode="json") for task in run.tasks],
            })
    return pending


@router.get("/activity/recent")
def get_recent_activity(current_user: dict = Depends(get_current_user)):
    """Recent workflow events across the signed-in user's runs."""
    return recent_activity(current_user)


@router.get("/errors/recent")
def get_recent_errors(current_user: dict = Depends(get_current_user)):
    """Failed runs belonging to the signed-in user, newest first."""
    failed = list_run_summaries(current_user, limit=50)
    return [
        {"id": run["id"], "project_id": run["project_id"], "project_name": run["project_name"],
         "status": run["status"], "current_agent": run["current_agent"], "updated_at": run["updated_at"],
         "message": run["error"] or f"Run failed during {run['current_agent']} execution."}
        for run in failed if run["status"] == RunStatus.FAILED.value
    ][:10]


@router.get("/notifications")
def get_notifications(current_user: dict = Depends(get_current_user)):
    """Items that need the user's attention: plans awaiting approval and recently failed runs."""
    items = []
    for approval in get_pending_approvals(current_user):
        items.append({"id": f"approval-{approval['id']}", "kind": "approval", "run_id": approval["id"],
                      "title": "Plan awaiting approval", "message": approval["requirement"][:120],
                      "project_name": approval["project_name"], "created_at": approval["updated_at"]})
    for failure in get_recent_errors(current_user)[:5]:
        items.append({"id": f"failure-{failure['id']}", "kind": "failure", "run_id": failure["id"],
                      "title": "Run failed", "message": failure["message"][:120],
                      "project_name": failure["project_name"], "created_at": failure["updated_at"]})
    return items


@router.websocket("/ws/dashboard/events")
async def dashboard_websocket(websocket: WebSocket):
    """Push the signed-in user's live run events to the dashboard, with a periodic heartbeat."""
    token = websocket.query_params.get("token")
    try:
        payload = decode_token(token or "")
        uid = payload.get("user_id")
        if not uid:
            raise HTTPException(status_code=401)
    except HTTPException:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    channel = owner_channel(str(uid))
    queue = event_broker.subscribe(channel)
    try:
        await pump_events(websocket, queue, HEARTBEAT_SECONDS)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        event_broker.unsubscribe(channel, queue)
