# Import the library that creates this Python web API.
from fastapi import FastAPI
# Import the browser-security middleware needed by a separate frontend server.
from fastapi.middleware.cors import CORSMiddleware
# Import the login-related URLs and rename the router to make its purpose clear here.
from routes.auth import router as auth_router
# Import the URLs used to start and monitor agent runs.
from routes.agent_runs import router as agent_runs_router
# Import the URLs that supply data for the dashboard.
from routes.dashboard import router as dashboard_router
# Import project, requirement, workspace and system-status URLs.
from routes.projects import router as projects_router
from routes.requirements import router as requirements_router
from routes.workspace import router as workspace_router
from routes.system import router as system_router, supabase_key_role
# Import deployment configuration used by CORS.
from config import settings
# Import Python's built-in logging tool for server messages.
import logging
import asyncio

logger = logging.getLogger(__name__)

# Create the single FastAPI application that Uvicorn starts.
app = FastAPI(title="ACG OJT API")

# Allow the local React development servers to call this API from a browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list(),
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Attach the login URLs, such as `/auth/google`, to the main application.
app.include_router(auth_router)
# Attach the agent-run URLs, such as `/agent-runs`, to the main application.
app.include_router(agent_runs_router)
# Attach the dashboard URLs, such as `/api/dashboard/summary`, to the main application.
app.include_router(dashboard_router)
# Attach project management, requirements, workspace and system-status URLs.
app.include_router(projects_router)
app.include_router(requirements_router)
app.include_router(workspace_router)
app.include_router(system_router)


def validate_security_config() -> list[str]:
    """Return security problems with the current configuration; refuse to start on them in production."""
    problems = []
    if settings.jwt_secret_key in {"", "your-secret-key-change-this"}:
        problems.append("JWT_SECRET_KEY is the insecure default; set a long random value.")
    if settings.supabase_url and supabase_key_role() == "anon":
        problems.append("SUPABASE_KEY is the public anon key; use the service_role key on the server and keep RLS enabled.")
    if settings.environment.lower() == "production" and problems:
        raise RuntimeError("Unsafe configuration: " + " ".join(problems))
    return problems


@app.on_event("startup")
async def on_startup():
    """Warn about unsafe settings and mark runs left in progress by a previous server process as interrupted."""
    for problem in validate_security_config():
        logger.warning("SECURITY: %s", problem)
    try:
        from agent.orchestrator.orchestrator import orchestrator
        count = await asyncio.to_thread(orchestrator.repository.mark_interrupted)
        if count:
            logger.warning("Marked %s run(s) interrupted by the previous server shutdown.", count)
    except Exception as error:
        logger.info("Startup reconciliation skipped: %s", error)

# Configure the standard format used for backend log messages.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


# A simple health-check URL for confirming that the API is running.
@app.get("/")
# This function runs when someone opens the root API URL.
async def root():
    # Return JSON that confirms the server is available.
    return {"message": "ACG OJT API is running"}


@app.get("/health")
async def health():
    """Return a lightweight readiness response for deployment platforms."""
    return {"status": "ok"}
