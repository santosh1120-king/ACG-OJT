-- ==============================================================================
-- ACG OJT - Complete Supabase PostgreSQL Database Schema
--
-- This schema provisions all relational and vector tables for the AutoDev OS:
-- 1. Authentication & Users
-- 2. Projects & Repositories
-- 3. RAG Knowledge & Vector Embeddings (pgvector)
-- 4. Autonomous Agent Runs & Durable Task Plans
-- 5. Execution Logs, Audit Trail, and Governance Approvals
--
-- Instructions: Run this in the Supabase SQL Editor to provision all tables.
-- ==============================================================================

-- Enable UUID extension for primary key generation.
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ==============================================================================
-- 1. USERS TABLE
-- Tracks authenticated developer profiles created via Google OAuth.
-- ==============================================================================
CREATE TABLE IF NOT EXISTS users (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,  -- Internal unique user ID
  email TEXT UNIQUE NOT NULL,                       -- Google account email address
  name TEXT NOT NULL,                              -- User's full display name
  avatar TEXT,                                     -- Google profile picture URL
  google_id TEXT UNIQUE NOT NULL,                  -- Google OAuth sub ID
  created_at TIMESTAMPTZ DEFAULT NOW(),            -- Timestamp of first registration
  updated_at TIMESTAMPTZ DEFAULT NOW()             -- Timestamp of last record update
);

-- Fast lookup indexes for login and token verification.
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_google_id ON users(google_id);

-- Enable Row Level Security (RLS) on users.
ALTER TABLE users ENABLE ROW LEVEL SECURITY;

-- Default permissive policies for backend service access.
CREATE POLICY "Allow inserts" ON users FOR INSERT WITH CHECK (true);
CREATE POLICY "Allow reads" ON users FOR SELECT USING (true);
CREATE POLICY "Allow updates" ON users FOR UPDATE USING (true);

-- Trigger function to keep updated_at current on modifications.
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_users_updated_at
  BEFORE UPDATE ON users
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- ==============================================================================
-- 2. PROJECTS TABLE
-- Stores workspace projects registered by users and linked to filesystem repos.
-- ==============================================================================
CREATE TABLE IF NOT EXISTS projects (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  owner_id UUID REFERENCES users(id) ON DELETE CASCADE,  -- The developer who owns this project
  name TEXT NOT NULL,                                     -- Project name (e.g. "Inventory Service")
  description TEXT NOT NULL DEFAULT '',                   -- Summary of what this codebase does
  repository_path TEXT,                                   -- Absolute filesystem path on server
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- ==============================================================================
-- 3. RAG KNOWLEDGE BASE & PGVECTOR STORAGE
-- Stores parsed project documents and 1536-dimensional embeddings (OpenAI text-embedding-3-small).
-- ==============================================================================
CREATE EXTENSION IF NOT EXISTS vector;

-- Track indexed files within a project repository.
CREATE TABLE IF NOT EXISTS project_documents (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  file_path TEXT NOT NULL,                                 -- Relative file path in project
  document_type TEXT NOT NULL,                             -- e.g. 'code', 'documentation', 'config'
  content_hash TEXT NOT NULL,                              -- MD5/SHA256 hash to detect changes
  indexing_status TEXT NOT NULL DEFAULT 'pending',         -- pending, indexed, or failed
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW(),
  UNIQUE(project_id, file_path, content_hash)
);

-- Store individual text chunks and their vector embeddings for semantic code retrieval.
CREATE TABLE IF NOT EXISTS knowledge_chunks (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  document_id UUID REFERENCES project_documents(id) ON DELETE CASCADE,
  chunk_index INTEGER NOT NULL,                            -- Position of chunk within document
  content TEXT NOT NULL,                                   -- Actual text / code snippet
  metadata JSONB NOT NULL DEFAULT '{}',                    -- Extra context (symbols, lines)
  embedding vector(1536),                                  -- 1536D embedding vector
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Performance indexes for vector similarity and project filtering.
CREATE INDEX IF NOT EXISTS idx_project_documents_project ON project_documents(project_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_project ON knowledge_chunks(project_id);
CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_embedding ON knowledge_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- Requirements backlog associated with projects.
CREATE TABLE IF NOT EXISTS requirements (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
  content TEXT NOT NULL,                                   -- Raw user requirement text
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- ==============================================================================
-- 4. AGENT RUNS & TASKS
-- Persists durable workflow execution states and generated implementation plans.
-- ==============================================================================
CREATE TABLE IF NOT EXISTS agent_runs (
  id UUID PRIMARY KEY,                                     -- Workflow run UUID
  project_id UUID REFERENCES projects(id) ON DELETE SET NULL,
  requirement TEXT NOT NULL,                               -- Submitted requirement description
  status TEXT NOT NULL,                                    -- planning, awaiting_approval, running, completed, failed, stopped
  current_agent TEXT NOT NULL,                             -- Active subagent (planner, coder, validator, etc.)
  current_task_id TEXT,                                    -- ID of current task being executed
  retry_count INTEGER NOT NULL DEFAULT 0,                  -- Number of validation retries
  approval_state TEXT NOT NULL DEFAULT 'pending',          -- pending, approved, or rejected
  created_at TIMESTAMPTZ DEFAULT NOW(),
  updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Individual planned tasks generated by the Planner Agent.
CREATE TABLE IF NOT EXISTS tasks (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE CASCADE,
  task_id TEXT NOT NULL,                                   -- e.g. "task-1"
  title TEXT NOT NULL,                                     -- Short task title
  description TEXT NOT NULL,                               -- Detailed implementation instructions
  dependencies JSONB NOT NULL DEFAULT '[]',                -- Array of prerequisite task IDs
  priority INTEGER NOT NULL DEFAULT 1,                     -- Task priority (1-5)
  acceptance_criteria JSONB NOT NULL DEFAULT '[]',         -- Criteria required to consider task done
  estimated_complexity TEXT NOT NULL,                      -- low, medium, or high
  validation_commands JSONB NOT NULL DEFAULT '[]',         -- Shell commands to test task in sandbox
  status TEXT NOT NULL DEFAULT 'pending',                  -- pending, running, passed, failed
  UNIQUE(agent_run_id, task_id)
);

-- ==============================================================================
-- 5. AUDIT TRAIL, GOVERNANCE APPROVALS, & ARTIFACTS
-- Detailed action logs for transparency and compliance.
-- ==============================================================================
CREATE TABLE IF NOT EXISTS agent_actions (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE CASCADE,
  agent TEXT NOT NULL,                                     -- Which agent acted (planner, coder, etc.)
  action_type TEXT NOT NULL,                               -- transition, patch_generated, validation_run
  result JSONB NOT NULL DEFAULT '{}',                      -- Output payload or command result
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Human-in-the-loop approval decisions.
CREATE TABLE IF NOT EXISTS approvals (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE CASCADE,
  approved BOOLEAN NOT NULL,                               -- True if human allowed execution
  notes TEXT,                                              -- Optional reviewer comments
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Generated artifacts such as unified git diff patches or test reports.
CREATE TABLE IF NOT EXISTS artifacts (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  agent_run_id UUID REFERENCES agent_runs(id) ON DELETE CASCADE,
  artifact_type TEXT NOT NULL,                             -- patch, report, architecture_map
  name TEXT NOT NULL,                                      -- Display name
  content JSONB NOT NULL DEFAULT '{}',                     -- Content data
  created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Key-value project-specific configuration settings.
CREATE TABLE IF NOT EXISTS settings (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,
  project_id UUID REFERENCES projects(id) ON DELETE CASCADE,
  key TEXT NOT NULL,
  value JSONB NOT NULL DEFAULT '{}',
  UNIQUE(project_id, key)
);

-- Foreign-key indexes for fast query filtering on the dashboard.
CREATE INDEX IF NOT EXISTS idx_agent_runs_project_id ON agent_runs(project_id);
CREATE INDEX IF NOT EXISTS idx_tasks_agent_run_id ON tasks(agent_run_id);
CREATE INDEX IF NOT EXISTS idx_agent_actions_run_id ON agent_actions(agent_run_id);
