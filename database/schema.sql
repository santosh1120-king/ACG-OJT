-- ==============================================================================
-- ACG OJT - Complete Supabase PostgreSQL Database Schema
--
-- This script is IDEMPOTENT: it is safe to run on an empty database, on a database that
-- only has the `users` table, and again after every application upgrade. It never drops
-- or rewrites existing data.
--
-- Provisions:
--   1. Users
--   2. Projects & requirements
--   3. RAG knowledge storage (pgvector)
--   4. Agent runs & durable task plans
--   5. Execution audit trail, approvals and artifacts
--
-- Run it in the Supabase SQL Editor. Afterwards, follow database/README.md to switch the
-- backend to the service_role key and then run database/security_rls.sql.
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ==============================================================================
-- 1. USERS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS users (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  email TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  avatar TEXT,
  google_id TEXT UNIQUE NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);
ALTER TABLE users ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_google_id ON users(google_id);

CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS update_users_updated_at ON users;
CREATE TRIGGER update_users_updated_at
  BEFORE UPDATE ON users
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- ==============================================================================
-- 2. PROJECTS & REQUIREMENTS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS projects (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  owner_id UUID REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  repository_path TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_projects_owner_id ON projects(owner_id);

DROP TRIGGER IF EXISTS update_projects_updated_at ON projects;
CREATE TRIGGER update_projects_updated_at
  BEFORE UPDATE ON projects
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

CREATE TABLE IF NOT EXISTS requirements (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
  content TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT NOW()
);
-- Columns added after the first release (no-ops when they already exist).
ALTER TABLE requirements ADD COLUMN IF NOT EXISTS title TEXT NOT NULL DEFAULT 'Untitled requirement';
ALTER TABLE requirements ADD COLUMN IF NOT EXISTS source TEXT NOT NULL DEFAULT 'manual';   -- manual | upload
ALTER TABLE requirements ADD COLUMN IF NOT EXISTS filename TEXT;
ALTER TABLE requirements ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();
CREATE INDEX IF NOT EXISTS idx_requirements_project_id ON requirements(project_id);

-- ==============================================================================
-- 3. RAG KNOWLEDGE BASE & PGVECTOR STORAGE
-- (Retrieval currently uses project-scoped lexical search; these tables are reserved for
--  embedding-based retrieval once an embedding provider is configured.)
-- ==============================================================================
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS project_documents (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  file_path TEXT NOT NULL,
  document_type TEXT NOT NULL,
  content_hash TEXT NOT NULL,
  indexing_status TEXT NOT NULL DEFAULT 'pending',
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(project_id, file_path, content_hash)
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  document_id UUID REFERENCES project_documents(id) ON DELETE CASCADE,
  chunk_index INTEGER NOT NULL,
  content TEXT NOT NULL,
  metadata JSONB NOT NULL DEFAULT '{}',
  embedding vector(1536),
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_project_documents_project ON project_documents(project_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_project ON knowledge_chunks(project_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_embedding ON knowledge_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- ==============================================================================
-- 4. AGENT RUNS & TASKS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS agent_runs (
  id UUID PRIMARY KEY,
  project_id UUID REFERENCES projects(id) ON DELETE SET NULL,
  requirement TEXT NOT NULL,
  status TEXT NOT NULL,
  current_agent TEXT NOT NULL,
  current_task_id TEXT,
  retry_count INTEGER NOT NULL DEFAULT 0,
  approval_state TEXT NOT NULL DEFAULT 'pending',
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);
-- Columns added after the first release (no-ops when they already exist).
ALTER TABLE agent_runs ADD COLUMN IF NOT EXISTS owner_id UUID REFERENCES users(id) ON DELETE CASCADE;
ALTER TABLE agent_runs ADD COLUMN IF NOT EXISTS repository_path TEXT;
ALTER TABLE agent_runs ADD COLUMN IF NOT EXISTS review_summary TEXT;
ALTER TABLE agent_runs ADD COLUMN IF NOT EXISTS plan_source TEXT;       -- gemini | openai | fallback
ALTER TABLE agent_runs ADD COLUMN IF NOT EXISTS error TEXT;

CREATE TABLE IF NOT EXISTS tasks (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE CASCADE,
  task_id TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL,
  dependencies JSONB NOT NULL DEFAULT '[]',
  priority INTEGER NOT NULL DEFAULT 1,
  acceptance_criteria JSONB NOT NULL DEFAULT '[]',
  estimated_complexity TEXT NOT NULL,
  validation_commands JSONB NOT NULL DEFAULT '[]',
  status TEXT NOT NULL DEFAULT 'pending',                  -- pending | running | retrying | passed | failed
  UNIQUE(agent_run_id, task_id)
);

-- ==============================================================================
-- 5. AUDIT TRAIL, GOVERNANCE APPROVALS & ARTIFACTS
-- ==============================================================================
CREATE TABLE IF NOT EXISTS agent_actions (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE CASCADE,
  agent TEXT NOT NULL,
  action_type TEXT NOT NULL,                               -- the event type, e.g. TASK_STARTED
  result JSONB NOT NULL DEFAULT '{}',                      -- the full event as published to the browser
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS approvals (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE CASCADE,
  approved BOOLEAN NOT NULL,
  notes TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW()
);
ALTER TABLE approvals ADD COLUMN IF NOT EXISTS decision TEXT;   -- approved | rejected | changes_requested

CREATE TABLE IF NOT EXISTS artifacts (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE CASCADE,
  artifact_type TEXT NOT NULL,                             -- patch | validation
  name TEXT NOT NULL,
  content JSONB NOT NULL DEFAULT '{}',
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS settings (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
  key TEXT NOT NULL,
  value JSONB NOT NULL DEFAULT '{}',
  UNIQUE(project_id, key)
);

CREATE INDEX IF NOT EXISTS idx_agent_runs_project_id ON agent_runs(project_id);
CREATE INDEX IF NOT EXISTS idx_agent_runs_owner_id ON agent_runs(owner_id);
CREATE INDEX IF NOT EXISTS idx_tasks_agent_run_id ON tasks(agent_run_id);
CREATE INDEX IF NOT EXISTS idx_agent_actions_run_id ON agent_actions(agent_run_id);
CREATE INDEX IF NOT EXISTS idx_approvals_run_id ON approvals(agent_run_id);
CREATE INDEX IF NOT EXISTS idx_artifacts_run_id ON artifacts(agent_run_id);
