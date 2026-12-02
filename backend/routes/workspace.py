"""Workspace access: browse, read, search, create, edit and delete files inside a project's repository."""
import asyncio
import os
import tempfile
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from agent.orchestrator.state import run_store
from agent.rag.retrieval import EXCLUDED_DIRS, SECRET_NAMES
from models.agent import FileWriteRequest, RunStatus
from services.access import get_owned_project, project_repository, user_id
from services.jwt import get_current_user
from services.workspace import workspace_service

router = APIRouter(prefix="/api/projects/{project_id}/workspace", tags=["workspace"])

MAX_TREE_ENTRIES = 5000
MAX_READ_BYTES = 1_000_000
MAX_SEARCH_RESULTS = 100


def _is_protected(relative: Path) -> bool:
    """Files the workspace API will never read or write: git internals and secret files."""
    parts = relative.parts
    name = relative.name.lower()
    return ".git" in parts or name in SECRET_NAMES or name.startswith(".env")


def _resolve(repository: Path, relative_path: str) -> tuple[Path, Path]:
    """Resolve a browser-supplied path safely, returning (absolute, relative)."""
    if not relative_path or "\x00" in relative_path:
        raise HTTPException(status_code=422, detail="A file path is required.")
    absolute = workspace_service.resolve_file(repository, relative_path)
    relative = absolute.relative_to(repository)
    if not relative.parts:
        raise HTTPException(status_code=422, detail="A file path is required.")
    if _is_protected(relative):
        raise HTTPException(status_code=403, detail="This file is protected and cannot be accessed from the workspace.")
    return absolute, relative


def _assert_not_running(project_id: str, user: dict) -> None:
    """Block edits while an agent run is changing the repository, to avoid conflicting writes."""
    for run in run_store.list_for_owner(user_id(user)):
        if run.project_id == project_id and run.status == RunStatus.RUNNING:
            raise HTTPException(status_code=409, detail="An agent run is modifying this repository. Try again when it finishes.")


def _is_binary(path: Path) -> bool:
    with open(path, "rb") as handle:
        return b"\x00" in handle.read(8192)


def _write_atomic(path: Path, content: str) -> None:
    """Write a file by replacing it in one step so a crash never leaves it half-written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
        os.replace(temporary, path)
    except Exception:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


@router.get("/tree")
def get_tree(project_id: str, current_user: dict = Depends(get_current_user)):
    """List the repository's folders and files (vendor and git folders are left out)."""
    repository = project_repository(get_owned_project(project_id, current_user))
    entries: list[dict] = []
    truncated = False
    for current, dirnames, filenames in os.walk(repository):
        dirnames[:] = sorted(name for name in dirnames if name not in EXCLUDED_DIRS)
        base = Path(current)
        for name in dirnames:
            entries.append({"path": (base / name).relative_to(repository).as_posix(), "name": name, "type": "dir"})
        for name in sorted(filenames):
            path = base / name
            relative = path.relative_to(repository)
            try:
                size = path.stat().st_size
            except OSError:
                continue
            entries.append({"path": relative.as_posix(), "name": name, "type": "file", "size": size,
                            "protected": _is_protected(relative)})
        if len(entries) >= MAX_TREE_ENTRIES:
            truncated = True
            break
    return {"root": repository.name, "entries": entries[:MAX_TREE_ENTRIES], "truncated": truncated}


@router.get("/file")
def read_file(project_id: str, path: str = Query(...), current_user: dict = Depends(get_current_user)):
    """Return a text file's contents."""
    repository = project_repository(get_owned_project(project_id, current_user))
    absolute, relative = _resolve(repository, path)
    if not absolute.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    size = absolute.stat().st_size
    if size > MAX_READ_BYTES:
        raise HTTPException(status_code=413, detail="File is too large to open in the editor.")
    if _is_binary(absolute):
        return {"path": relative.as_posix(), "size": size, "binary": True, "content": ""}
    return {"path": relative.as_posix(), "size": size, "binary": False,
            "content": absolute.read_text(encoding="utf-8", errors="replace")}


@router.put("/file")
def save_file(project_id: str, payload: FileWriteRequest, current_user: dict = Depends(get_current_user)):
    """Overwrite an existing text file."""
    repository = project_repository(get_owned_project(project_id, current_user))
    _assert_not_running(project_id, current_user)
    absolute, relative = _resolve(repository, payload.path)
    if not absolute.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    if _is_binary(absolute):
        raise HTTPException(status_code=415, detail="Binary files cannot be edited.")
    _write_atomic(absolute, payload.content)
    return {"path": relative.as_posix(), "size": absolute.stat().st_size}


@router.post("/file", status_code=201)
def create_file(project_id: str, payload: FileWriteRequest, current_user: dict = Depends(get_current_user)):
    """Create a new file (and any missing parent folders); fails if the file already exists."""
    repository = project_repository(get_owned_project(project_id, current_user))
    _assert_not_running(project_id, current_user)
    absolute, relative = _resolve(repository, payload.path)
    if absolute.exists():
        raise HTTPException(status_code=409, detail="A file or folder with that name already exists.")
    _write_atomic(absolute, payload.content)
    return {"path": relative.as_posix(), "size": absolute.stat().st_size}


@router.delete("/file", status_code=204)
def delete_file(project_id: str, path: str = Query(...), current_user: dict = Depends(get_current_user)):
    """Delete one file (folders cannot be deleted from the browser)."""
    repository = project_repository(get_owned_project(project_id, current_user))
    _assert_not_running(project_id, current_user)
    absolute, _relative = _resolve(repository, path)
    if not absolute.is_file():
        raise HTTPException(status_code=404, detail="File not found")
    absolute.unlink()


def _search(repository: Path, query: str) -> list[dict]:
    needle = query.lower()
    results: list[dict] = []
    for current, dirnames, filenames in os.walk(repository):
        dirnames[:] = [name for name in dirnames if name not in EXCLUDED_DIRS]
        for name in filenames:
            path = Path(current) / name
            relative = path.relative_to(repository)
            if _is_protected(relative):
                continue
            try:
                if path.stat().st_size > MAX_READ_BYTES or _is_binary(path):
                    continue
                for number, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), start=1):
                    if needle in line.lower():
                        results.append({"path": relative.as_posix(), "line": number, "text": line.strip()[:240]})
                        if len(results) >= MAX_SEARCH_RESULTS:
                            return results
            except OSError:
                continue
    return results


@router.get("/search")
async def search_files(project_id: str, q: str = Query(..., min_length=2, max_length=200),
                       current_user: dict = Depends(get_current_user)):
    """Find lines containing the query text across the project's readable files."""
    repository = await asyncio.to_thread(lambda: project_repository(get_owned_project(project_id, current_user)))
    results = await asyncio.to_thread(_search, repository, q)
    return {"query": q, "results": results, "truncated": len(results) >= MAX_SEARCH_RESULTS}
