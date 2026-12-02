import asyncio
import logging
from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect
from agent.common.events import event_broker
from agent.memory.context_manager import RunRepository
from agent.orchestrator.orchestrator import orchestrator
from agent.orchestrator.state import run_store
from config import settings
from models.agent import AgentRunResponse, ApprovalRequest, RunStatus, StartRunRequest
from services.access import get_owned_project, get_owned_run, project_repository, user_id
from services.jwt import decode_token, get_current_user
from services.runs import list_run_summaries
from services.streaming import pump_events

logger = logging.getLogger(__name__)

# Every agent-run endpoint starts with `/agent-runs`.
router = APIRouter(prefix="/agent-runs", tags=["agent-runs"])

HEARTBEAT_SECONDS = 25


@router.post("", response_model=AgentRunResponse, status_code=201)
async def start_agent_run(request: StartRunRequest, current_user: dict = Depends(get_current_user)):
    """Create a new AI workflow from the user's written requirement, using the project's own repository."""
    if not request.project_id:
        raise HTTPException(status_code=422, detail="Choose a project to run the agent against.")
    # The repository folder always comes from the stored project; a browser can never choose its own path.
    project = await asyncio.to_thread(get_owned_project, request.project_id, current_user)
    repository = await asyncio.to_thread(project_repository, project)
    safe_request = request.model_copy(update={"repository_path": str(repository)})
    return await orchestrator.start(safe_request, owner_id=user_id(current_user))


@router.get("")
def list_agent_runs(project_id: str | None = Query(default=None), status: str | None = Query(default=None),
                    limit: int = Query(default=100, ge=1, le=200), current_user: dict = Depends(get_current_user)):
    """List the signed-in user's runs (live and historical), newest first."""
    runs = list_run_summaries(current_user, project_id=project_id, limit=limit)
    if status:
        wanted = {item.strip() for item in status.split(",")}
        runs = [run for run in runs if run["status"] in wanted]
    return runs


@router.get("/{run_id}", response_model=AgentRunResponse)
def get_agent_run(run_id: str, current_user: dict = Depends(get_current_user)):
    return get_owned_run(run_id, current_user)


def _event_history(run_id: str) -> list[dict]:
    """Events for a run: the live in-memory log if present, otherwise the stored audit trail."""
    events = run_store.get_events(run_id)
    if events:
        return [event.model_dump(mode="json") for event in events]
    try:
        return [action["result"] for action in RunRepository().list_actions(run_id) if action.get("result", {}).get("id")]
    except Exception as error:
        logger.warning("Could not load stored events for run %s: %s", run_id, error)
        return []


@router.get("/{run_id}/events/history")
def get_event_history(run_id: str, current_user: dict = Depends(get_current_user)):
    """Return the events a run has produced so far, oldest first."""
    get_owned_run(run_id, current_user)
    return _event_history(run_id)


@router.post("/{run_id}/approval", response_model=AgentRunResponse)
async def approve_agent_run(run_id: str, approval: ApprovalRequest, current_user: dict = Depends(get_current_user)):
    """Record a human decision, then continue, revise or stop an awaiting run."""
    existing_run = await asyncio.to_thread(get_owned_run, run_id, current_user)
    if approval.request_changes and not (approval.notes or "").strip():
        raise HTTPException(status_code=422, detail="Describe the changes you want so the planner can revise the plan.")
    if approval.approved and not approval.request_changes:
        # Two runs must never edit the same repository at once.
        for other in run_store.list_for_owner(user_id(current_user)):
            if other.id != run_id and other.project_id == existing_run.project_id and other.status == RunStatus.RUNNING:
                raise HTTPException(status_code=409, detail="Another run is already executing in this project.")
    run = await orchestrator.approve(run_id, approval, settings.agent_workspace)
    if not run:
        raise HTTPException(status_code=409, detail="Run is not awaiting approval")
    return run


@router.websocket("/{run_id}/events")
async def agent_run_events(websocket: WebSocket, run_id: str):
    """Stream live workflow events to one authenticated browser tab, starting with the events so far."""
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=1008)
        return
    try:
        payload = decode_token(token)
        # Only the run's owner may listen: check ownership before accepting the connection.
        await asyncio.to_thread(get_owned_run, run_id, {"id": payload.get("user_id")})
    except HTTPException:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    # Subscribe before replaying history so no event can fall between the two; the browser removes duplicates by id.
    queue = event_broker.subscribe(run_id)
    try:
        for event in await asyncio.to_thread(_event_history, run_id):
            await websocket.send_json(event)
        await pump_events(websocket, queue, HEARTBEAT_SECONDS)
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        event_broker.unsubscribe(run_id, queue)
