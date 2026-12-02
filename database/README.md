# Database - ACG OJT

Supabase PostgreSQL. The backend is the **only** client of these tables; browsers never talk to Supabase.

## Setup (in this order)

1. **`schema.sql`** - run in the Supabase SQL Editor. Creates every table, column and index.
   It is idempotent: safe on an empty database, on one that only has `users`, and again after each upgrade.
2. **Switch the backend to the `service_role` key.** In the Supabase dashboard open
   *Project Settings -> API* and copy the `service_role` secret into `SUPABASE_KEY` in `backend/.env`
   (server only; never put it in the frontend). Restart the backend.
3. **`security_rls.sql`** - run it *after* step 2. It enables Row Level Security with no public policies
   and revokes the default `anon`/`authenticated` privileges, so the public anon key can no longer read users or any project data.

> Running `security_rls.sql` while the backend still uses the **anon** key will make every request fail.
> The backend logs a `SECURITY:` warning at startup, and *Settings -> System status* shows
> the key role, while the key is still `anon`.

`backend/supabase_setup.sql` is the original users-only script. It is superseded by `schema.sql`
(do not run it first: its permissive policies are exactly what `security_rls.sql` removes).

## Tables

| Table | Purpose |
|---|---|
| `users` | Google-authenticated developers |
| `projects` | A user's registered repository workspaces (`owner_id` = owner) |
| `requirements` | Requirements saved per project - typed or extracted from uploaded documents (`title`, `source`, `filename`) |
| `agent_runs` | One workflow run (`owner_id`, `status`, `plan_source`, `review_summary`, `error`) |
| `tasks` | The plan: tasks with priority, dependencies, acceptance criteria, validation commands and live status |
| `agent_actions` | Immutable audit trail; `result` holds the full event published to the browser |
| `approvals` | Human decisions: `approved`, `rejected` or `changes_requested`, with notes |
| `artifacts` | Generated patches and validation reports per attempt (`artifact_type` = `patch` or `validation`) |
| `project_documents`, `knowledge_chunks` | Reserved for pgvector retrieval (not yet populated - retrieval is currently lexical and project-scoped) |
| `settings` | Reserved for per-project settings |

## Ownership model

Every route checks ownership server-side: a project belongs to `projects.owner_id`; requirements, runs, tasks,
actions, approvals and artifacts are reachable only through a project (or `agent_runs.owner_id`) the signed-in user owns.
Because the backend uses the `service_role` key (which bypasses RLS), **these application checks are the access control**;
RLS exists to ensure nothing *else* can reach the data.
