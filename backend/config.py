# Import the settings base class; it can read values from environment variables.
from pydantic_settings import BaseSettings
# Import the helper that reads a local `.env` file during development.
from dotenv import load_dotenv
from pathlib import Path

# Load local secret/configuration values before the Settings class is created.
load_dotenv()


# Group every configurable backend value in one place.
class Settings(BaseSettings):
    # The web address of this project's Supabase database.
    supabase_url: str = ""
    # The secret Supabase key used to authenticate database requests.
    supabase_key: str = ""
    # The Google application ID used to verify Google sign-ins.
    google_client_id: str = ""
    # The secret used to sign this application's login tokens.
    jwt_secret_key: str = "your-secret-key-change-this"
    # The signing method used for those login tokens.
    jwt_algorithm: str = "HS256"
    # How many minutes a user stays signed in before needing a new token.
    access_token_expire_minutes: int = 30
    # The OpenAI key used by the planning and coding agents.
    openai_api_key: str = ""
    # The OpenAI model name used by those agents.
    openai_model: str = "gpt-4o-mini"
    # The Gemini key used by the planning and coding agents when configured.
    gemini_api_key: str = ""
    # The Gemini model name used by those agents.
    gemini_model: str = "gemini-3.8-flash"
    # Groq key and model. When set, Groq is used instead of Gemini or OpenAI.
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    # How many characters of project code to send per Groq request (the free tier has a small token budget).
    groq_context_chars: int = 12000
    # Comma-separated browser origins allowed to call the deployed API.
    cors_origins: str = ""
    # The folder made available to the isolated coding container.
    agent_workspace: str = "/workspace"
    # The only host directory that may be mounted into an agent container.
    agent_workspace_root: str = "/workspace"
    # The Docker image used to run generated commands safely.
    docker_image: str = "acg-agent-sandbox:latest"
    # The maximum number of validation retries allowed for one run.
    agent_max_retries: int = 2
    # The longest a Docker command may run before it is stopped.
    agent_command_timeout_seconds: int = 120
    # "production" makes the server refuse to start with an unsafe security configuration.
    environment: str = "development"
    # Comma-separated emails allowed to use the app. Empty means any Google account may sign in.
    allowed_emails: str = ""
    # Limit context collection and RAG results to predictable sizes.
    rag_chunk_size: int = 1600
    rag_chunk_overlap: int = 200
    rag_max_results: int = 8

    def workspace_root_path(self) -> Path:
        """Return the resolved host workspace root used for path containment checks."""
        return Path(self.agent_workspace_root).expanduser().resolve()

    def email_allowed(self, email: str | None) -> bool:
        """True when no allowlist is configured, or the email is on it (case-insensitive)."""
        allowed = {item.strip().lower() for item in self.allowed_emails.split(",") if item.strip()}
        return not allowed or (email or "").strip().lower() in allowed

    def cors_origin_list(self) -> list[str]:
        """Return configured CORS origins, retaining local development defaults."""
        local_origins = [
            "http://localhost:5173", "http://localhost:5174", "http://localhost:3000",
            "http://127.0.0.1:5173", "http://127.0.0.1:5174",
        ]
        configured = [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]
        return list(dict.fromkeys([*local_origins, *configured]))


# Create one shared settings object for the rest of the backend to import.
settings = Settings()
