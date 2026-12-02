# AutoDev OS Codebase Guide

A plain-language map of the project. Read it before opening the code: it says where each feature lives.

## What the application does

A user signs in with Google, registers a project (a repository folder on the server), writes or uploads requirements,
and starts an **agent run**. The agents plan the work, a human approves the plan, then the agents write code, apply it
and test it inside a Docker sandbox, retry with the failure output when tests fail, and hand back a reviewed result.

Three parts:

1. `frontend/` - React + Vite + Tailwind single-page app.
2. `backend/` - FastAPI server: API, authentication, the LangGraph agent workflow, WebSockets.
3. `database/` - SQL for Supabase (PostgreSQL). See `database/README.md` for the setup order.

## Backend (`backend/`)

- `main.py` - creates the app, CORS, includes every router, checks security settings at startup and marks runs left
  in progress by a previous server process as failed.
- `config.py` - all settings from environment variables. `database.py` - the Supabase HTTP client (a shared pooled
  connection, URL-encoded filters, `select/eq/in_/order/limit/insert/update/delete`) and `describe_db_error`.

### `routes/` (URLs)
| File | URLs |
|---|---|
| `auth.py` | `POST /auth/google`, `GET/PATCH /auth/me` |
| `projects.py` | `/api/projects` list, create, get, update, delete (with ownership and repository-overlap checks) |
| `requirements.py` | `/api/projects/{id}/requirements` CRUD and `/upload` (txt, md, docx, pdf) |
| `workspace.py` | `/api/projects/{id}/workspace/` `tree`, `file` (read/save/create/delete), `search` |
| `agent_runs.py` | `/agent-runs` start, list, get, `/events/history`, `/approval`, and the run WebSocket |
| `dashboard.py` | `/api/dashboard/summary`, `/runs/active`, `/approvals/pending`, `/activity/recent`, `/errors/recent`, `/notifications`, dashboard WebSocket |
| `system.py` | `/api/system/status` - database schema, key role, AI provider, Docker, limits |

### `services/`
- `access.py` - **every ownership check lives here** (`get_owned_project`, `get_owned_run`...). A repository path always
  comes from the stored project, never from the browser.
- `runs.py` - merges live and stored runs for lists; `documents.py` - text extraction and upload validation;
  `workspace.py` - keeps file paths inside the workspace root; `jwt.py`, `google.py` - sign-in;
  `redact.py` - removes secrets from anything stored or shown; `streaming.py` - the WebSocket send loop.

### `agent/` (the workflow engine)
- `orchestrator/graph.py` - the two LangGraph state graphs (planning, execution) and the retry/stop rules.
  **Every value nodes pass to each other must be declared in `WorkflowState`**, or LangGraph silently drops it.
- `orchestrator/orchestrator.py` - the nodes: emits typed events, persists everything, enforces the approval gate,
  reverts a failed attempt before a retry. `patch_utils.py` - reads diffs and refuses unsafe paths.
- `planner/` (tasks, dependency ordering, unsafe-command removal), `architect/`, `coder/` (patch from the most relevant
  files, never secrets), `executor/` (Docker + `command_policy.py`), `validator/`, `debugger/` (classifies failures and
  writes the feedback the coder reads), `reviewer/`, `rag/retrieval.py` (project-scoped lexical search),
  `memory/context_manager.py` (Supabase persistence), `common/events.py` (live event broker).

### `tests/`
`python -m pytest` runs 176 tests. `fake_postgrest.py` is an in-memory emulation of Supabase's REST API, so route and
workflow tests exercise the real query-building code and two-user isolation. `base.py` sets up users, a workspace root
and a fake database.

## Frontend (`frontend/src/`)

- `App.jsx` - routes and route guards; pages load on demand. `main.jsx` - entry point.
- `index.css` + `tailwind.config.js` - **the design system**: colour, typography, radius and shadow tokens as CSS
  variables with light and dark values. Use the semantic names (`bg-surface`, `text-ink-2`, `text-brand`...), not raw colours.
- `context/` - `AuthContext` (session), `ThemeContext` (light/dark/system), `LiveContext` (one WebSocket for the
  header, sidebar badge and dashboard).
- `services/api.js` - every backend call; `services/socket.js` - WebSocket with automatic reconnection.
- `hooks/` - `useAsync`, `useLiveRun` (run + history + live events, de-duplicated by id), `useProjectSelection`.
- `lib/` - pure, tested logic: `workflow.js` (event labels, merging, pipeline stage states), `diff.js`, `highlight.js`, `format.js`.
- `components/ui/` - Button, IconButton (requires an accessible label), Tooltip, Modal, ConfirmDialog, Dropdown, Tabs,
  DataTable, StatusBadge, MetricCard, Field, Toast and the Loading/Error/Empty states.
- `components/layout/` - AppShell, Sidebar (collapsible, mobile drawer), Header (search, connection, theme, notifications, user menu).
- `components/runs/`, `components/workspace/`, `components/code/`, `components/projects/`, `components/dashboard/` - feature pieces.
- `pages/` - Dashboard, ProjectsPage, ProjectDetail, Requirements, RunsPage, **RunMonitor**, **Workspace**, Reviews, History, Settings, Login, NotFound.

Run `npm test` (60 tests) and `npm run build` in `frontend/`.

## Typical request flow

1. The browser signs in with Google; the backend returns a session token stored in `localStorage`.
2. The user creates a project -> `projects.py` checks the folder is inside the workspace root and not owned by anyone else.
3. Starting a run -> `agent_runs.py` looks up the project's repository, `orchestrator.start` creates the run and the planning graph runs in the background.
4. Each step emits an event: stored in `agent_actions`, kept in memory and pushed over the WebSocket. The run screen merges the stored history with the live stream.
5. The run waits at the approval gate. Approve -> the execution graph runs; request changes -> the planner revises; reject -> stop.
