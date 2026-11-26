# Autonomous Coding Agent setup

Set these backend environment variables before starting the API:

```env
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.8-flash
CORS_ORIGINS=https://app.example.com
SUPABASE_URL=
SUPABASE_KEY=
AGENT_WORKSPACE=/absolute/path/to/target/repository
# Parent directory that contains every project workspace. A submitted repository path
# must be inside this directory before it can be bind-mounted into Docker.
AGENT_WORKSPACE_ROOT=/absolute/path/to/agent-workspaces
DOCKER_IMAGE=acg-agent-sandbox:latest
AGENT_MAX_RETRIES=2
AGENT_COMMAND_TIMEOUT_SECONDS=120
```

Set either `GEMINI_API_KEY` or `OPENAI_API_KEY`. When both are present, Gemini is used for planning and patch generation. Keep real keys only in `backend/.env` (which is gitignored), your deployment secret store, or environment variables—never commit them to `.env.example`.

Build the isolated execution image from the repository root:

```sh
docker build -f Dockerfile.agent-sandbox -t acg-agent-sandbox:latest .
```

Install backend dependencies with `pip install -r requirements.txt`, then apply `database/schema.sql` in Supabase. The schema enables `pgvector` and adds project-document/chunk tables for embedding storage. The API keeps a short-lived in-memory copy of active runs for WebSocket delivery; Supabase stores the durable run, plan, action, and approval records.

Start the API from `backend/` with `uvicorn main:app --reload`. Start the UI from `frontend/` with `npm run dev`.

The executor invokes Docker with no network, CPU and memory limits, and a bind mount only for `AGENT_WORKSPACE`. Generated commands are never run directly on the API host.
