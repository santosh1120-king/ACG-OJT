"""System status: tells the signed-in user which external services are ready, so features never fail silently."""
import asyncio
import base64
import json
import time
import httpx
from fastapi import APIRouter, Depends
from agent.orchestrator.orchestrator import orchestrator
from config import settings
from database import get_supabase
from services.jwt import get_current_user

router = APIRouter(prefix="/api/system", tags=["system"])

REQUIRED_TABLES = ["users", "projects", "requirements", "agent_runs", "tasks", "agent_actions", "approvals", "artifacts"]
CACHE_SECONDS = 20
_cache: dict = {"at": 0.0, "value": None}


def supabase_key_role() -> str:
    """Classify the configured Supabase key as `anon` (public) or `service_role` (server) without verifying it.

    Newer `sb_publishable_` / `sb_secret_` keys are not JWTs; they map to the same two roles.
    """
    if settings.supabase_key.startswith("sb_publishable_"):
        return "anon"
    if settings.supabase_key.startswith("sb_secret_"):
        return "service_role"
    try:
        segment = settings.supabase_key.split(".")[1]
        segment += "=" * (-len(segment) % 4)
        return json.loads(base64.urlsafe_b64decode(segment)).get("role", "unknown")
    except Exception:
        return "unknown"


def probe_database() -> dict:
    """Check that Supabase answers and that every required table (and the newest columns) exist."""
    missing: list[str] = []
    reachable = True
    supabase = get_supabase()
    for table in REQUIRED_TABLES:
        try:
            supabase.table(table).select("id").limit(1).execute()
        except httpx.HTTPStatusError as error:
            if error.response.status_code == 404:
                missing.append(table)
        except Exception:
            reachable = False
            break
    migration_applied = False
    if reachable and "agent_runs" not in missing and "requirements" not in missing:
        try:
            supabase.table("agent_runs").select("owner_id").limit(1).execute()
            supabase.table("requirements").select("title").limit(1).execute()
            migration_applied = True
        except Exception:
            migration_applied = False
    return {
        "reachable": reachable,
        "missing_tables": missing,
        "schema_ready": reachable and not missing and migration_applied,
        "key_role": supabase_key_role(),
    }


@router.get("/status")
async def system_status(current_user: dict = Depends(get_current_user)):
    """Report database, AI provider, Docker sandbox and security configuration."""
    now = time.monotonic()
    if _cache["value"] and now - _cache["at"] < CACHE_SECONDS:
        return _cache["value"]
    database, docker = await asyncio.gather(asyncio.to_thread(probe_database), orchestrator.executor.is_available())
    provider = "groq" if settings.groq_api_key else "gemini" if settings.gemini_api_key else "openai" if settings.openai_api_key else "none"
    value = {
        "database": database,
        "llm": {
            "provider": provider,
            "configured": provider != "none",
            "model": {"groq": settings.groq_model, "gemini": settings.gemini_model, "openai": settings.openai_model}.get(provider),
        },
        "docker": {"available": docker, "image": settings.docker_image},
        "agent": {
            "max_retries": settings.agent_max_retries,
            "command_timeout_seconds": settings.agent_command_timeout_seconds,
            "workspace_root": str(settings.workspace_root_path()),
        },
        "security": {
            "default_jwt_secret": settings.jwt_secret_key in {"", "your-secret-key-change-this"},
            "google_configured": bool(settings.google_client_id),
        },
    }
    _cache.update(at=now, value=value)
    return value
