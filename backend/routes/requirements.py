"""Requirements management: write, upload, edit and delete the requirements saved against a project."""
import asyncio
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from database import get_supabase
from models.agent import RequirementCreateRequest, RequirementUpdateRequest
from services.access import db_unavailable, get_owned_project
from services.documents import MAX_UPLOAD_BYTES, DocumentError, SUPPORTED_EXTENSIONS, extract_text
from services.jwt import get_current_user

router = APIRouter(prefix="/api/projects/{project_id}/requirements", tags=["requirements"])


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _get_requirement(project_id: str, requirement_id: str) -> dict:
    """Load one requirement that belongs to the (already authorised) project."""
    try:
        rows = get_supabase().table("requirements").select("*").eq("id", requirement_id).eq("project_id", project_id).execute().data or []
    except Exception as error:
        raise db_unavailable(error) from error
    if not rows:
        raise HTTPException(status_code=404, detail="Requirement not found")
    return rows[0]


def _insert(row: dict) -> dict:
    try:
        created = get_supabase().table("requirements").insert(row).execute().data
    except Exception as error:
        raise db_unavailable(error) from error
    return created[0] if created else row


@router.get("")
def list_requirements(project_id: str, current_user: dict = Depends(get_current_user)):
    """List a project's saved requirements, newest first."""
    get_owned_project(project_id, current_user)
    try:
        return get_supabase().table("requirements").select("*").eq("project_id", project_id).order("created_at", desc=True).execute().data or []
    except Exception as error:
        raise db_unavailable(error) from error


@router.post("", status_code=201)
def create_requirement(project_id: str, payload: RequirementCreateRequest, current_user: dict = Depends(get_current_user)):
    """Save a typed requirement."""
    get_owned_project(project_id, current_user)
    return _insert({"project_id": project_id, "title": payload.title.strip(), "content": payload.content,
                    "source": "manual", "updated_at": _now()})


@router.post("/upload", status_code=201)
async def upload_requirement(project_id: str, file: UploadFile = File(...), current_user: dict = Depends(get_current_user)):
    """Parse an uploaded document (txt, md, docx, pdf...) and store its text as a requirement."""
    await asyncio.to_thread(get_owned_project, project_id, current_user)
    filename = (file.filename or "document").replace("\\", "/").split("/")[-1][:200]
    # Read one byte past the limit so oversize files are detected without loading them whole.
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    try:
        text, truncated = await asyncio.to_thread(extract_text, filename, data)
    except DocumentError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    stem = filename.rsplit(".", 1)[0] or "Uploaded requirement"
    created = await asyncio.to_thread(_insert, {
        "project_id": project_id, "title": stem[:200], "content": text,
        "source": "upload", "filename": filename, "updated_at": _now(),
    })
    return {**created, "truncated": truncated}


@router.get("/supported-types")
def supported_types(project_id: str, current_user: dict = Depends(get_current_user)):
    """Tell the browser which file types the upload accepts."""
    get_owned_project(project_id, current_user)
    return {"extensions": sorted(SUPPORTED_EXTENSIONS), "max_bytes": MAX_UPLOAD_BYTES}


@router.put("/{requirement_id}")
def update_requirement(project_id: str, requirement_id: str, payload: RequirementUpdateRequest,
                       current_user: dict = Depends(get_current_user)):
    """Edit a saved requirement."""
    get_owned_project(project_id, current_user)
    existing = _get_requirement(project_id, requirement_id)
    changes = {key: value for key, value in payload.model_dump(exclude_unset=True).items() if value is not None}
    if not changes:
        return existing
    changes["updated_at"] = _now()
    try:
        updated = get_supabase().table("requirements").update(changes).eq("id", requirement_id).eq("project_id", project_id).execute().data
    except Exception as error:
        raise db_unavailable(error) from error
    return updated[0] if updated else {**existing, **changes}


@router.delete("/{requirement_id}", status_code=204)
def delete_requirement(project_id: str, requirement_id: str, current_user: dict = Depends(get_current_user)):
    """Delete a saved requirement."""
    get_owned_project(project_id, current_user)
    _get_requirement(project_id, requirement_id)
    try:
        get_supabase().table("requirements").delete().eq("id", requirement_id).eq("project_id", project_id).execute()
    except Exception as error:
        raise db_unavailable(error) from error
