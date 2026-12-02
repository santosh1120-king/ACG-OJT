# Autonomous Coding Agent setup

## 1. Configure the backend

Create `backend/.env` (it is gitignored; start from `.env.example`):

```env
# --- AI provider: set ONE (Gemini wins if both are set) ---
GEMINI_API_KEY=
GEMINI_MODEL=gemini-3.8-flash
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4o-mini

# --- Database: use the service_role key, never the anon key (see database/README.md) ---
SUPABASE_URL=
SUPABASE_KEY=

# --- Auth ---
GOOGLE_CLIENT_ID=
JWT_SECRET_KEY=          # long random string; the default value is refused when ENVIRONMENT=production
ENVIRONMENT=development  # set to "production" to make unsafe settings a startup error

# --- Agent sandbox ---
# Every project repository must live inside AGENT_WORKSPACE_ROOT. Create the folders first.
AGENT_WORKSPACE_ROOT=/absolute/path/to/agent-workspaces
AGENT_WORKSPACE=/absolute/path/to/agent-workspaces
DOCKER_IMAGE=acg-agent-sandbox:latest
AGENT_MAX_RETRIES=2                 # retries per task after a failed validation (so up to 3 attempts)
AGENT_COMMAND_TIMEOUT_SECONDS=120
CORS_ORIGINS=https://app.example.com
```

Without an AI key the app still runs, but the plan is a single placeholder task and the coder cannot write code. The
dashboard, the run screen and *Settings -> System* all say so. Without Docker, plans can be created and approved but
nothing can be applied or validated; the run fails fast with "Docker is not available" instead of retrying.

## 2. Install and start

```sh
cd backend
python -m venv venv && venv\Scripts\activate      # Windows; use `source venv/bin/activate` elsewhere
pip install -r requirements.txt
uvicorn main:app --reload                          # http://localhost:8000
```

```sh
cd frontend
npm install
npm run dev                                        # http://localhost:5173
```

## 3. Database

Follow `database/README.md`: run `schema.sql`, switch `SUPABASE_KEY` to the `service_role` key, then run `security_rls.sql`.
*Settings -> System* shows whether the schema is ready and which key role the server is using.

## 4. Build the Docker sandbox image

```sh
docker build -f Dockerfile.agent-sandbox -t acg-agent-sandbox:latest .
```

Every generated command runs in a container with **no network**, 1 GB memory, 1 CPU, a 256-process limit, all Linux
capabilities dropped (except the two file-ownership ones git needs), `no-new-privileges`, and only the project folder
mounted. A command that times out has its container killed, not just the client process. Generated commands never run on
the API host. A command-policy check runs first and rejects obviously destructive commands (recursive `rm`, `git push`,
`curl`, `docker`, ...). Patches written by the model are also refused if they touch `..` paths, absolute paths, `.git/`
or secret files such as `.env`.

## 5. How a run works

1. **Planner** (LLM) turns the requirement and relevant code excerpts into tasks with priority, dependencies, acceptance
   criteria and validation commands; the server orders them by dependency and removes unsafe commands.
2. **Architect** inspects the repository. The run then **pauses for human approval** (approve, request changes with
   notes, or reject).
3. For each task: **Coder** prepares a unified diff -> **Executor** applies it with `git apply` in Docker ->
   **Validator** runs the task's commands in Docker -> on failure **Debugger** classifies the problem, the failed attempt
   is **reverted**, and the Coder retries with the failure output (bounded by `AGENT_MAX_RETRIES` per task).
4. **Reviewer** summarises the result; a human reviews the changes in the UI.

Live progress is streamed over WebSockets and every event is stored in `agent_actions`, so finished runs can be reopened
after a restart. Runs that were in progress when the server stopped are marked failed on the next start.

## 6. Tests

```sh
cd backend && pip install pytest pytest-timeout && python -m pytest        # 176 tests
cd frontend && npm test                                                     # 60 tests
```
