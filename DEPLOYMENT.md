# Deployment checklist

Deploy the frontend and backend separately. The frontend needs the public backend URL at build time; the backend needs the deployed frontend URL for CORS.

## Backend

Set these environment variables in the hosting provider's secret/configuration settings:

```env
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-supabase-service-role-key   # NOT the anon key
ENVIRONMENT=production
GOOGLE_CLIENT_ID=your-google-client-id
JWT_SECRET_KEY=a-long-random-secret
GEMINI_API_KEY=your-gemini-key
GEMINI_MODEL=gemini-3.8-flash
AGENT_WORKSPACE_ROOT=/srv/agent-workspaces
AGENT_WORKSPACE=/srv/agent-workspaces
DOCKER_IMAGE=acg-agent-sandbox:latest
CORS_ORIGINS=https://app.example.com
```

Use this start command from `backend/`:

```sh
uvicorn main:app --host 0.0.0.0 --port "${PORT:-8000}"
```

Create the workspace-root directory and the repository subdirectories before registering projects in the UI. Apply `database/schema.sql` to Supabase before the first deployment, switch `SUPABASE_KEY` to the `service_role` key, then apply `database/security_rls.sql` (see `database/README.md` for why the order matters). The platform health check is `GET /health`.

## Frontend

Configure the build environment:

```env
VITE_GOOGLE_CLIENT_ID=your-google-client-id
VITE_API_BASE_URL=https://api.example.com
```

Build with `npm ci && npm run build` from `frontend/`. Add the deployed frontend URL to the authorized JavaScript origins in Google Cloud OAuth and use the same URL in the backend's `CORS_ORIGINS`.

## Before going live

- Keep real keys only in the deployment secret store; never commit `.env` files.
- Configure the deployed workspace root as persistent storage and ensure the backend process can read it.
- If agent execution is enabled, make Docker available to the backend host and build `acg-agent-sandbox:latest` from `Dockerfile.agent-sandbox`.

- With `ENVIRONMENT=production` the backend refuses to start if `JWT_SECRET_KEY` is the default or `SUPABASE_KEY` is the anon key.
- After deploying, open *Settings -> System* to confirm the database schema, AI provider and Docker sandbox are all reported ready.
- WebSocket connections pass the session token in the URL query string (browsers cannot set headers on WebSockets). Make sure your proxy or host does not write full request URLs to its access logs.
