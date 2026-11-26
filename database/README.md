# Database Schema - ACG OJT

This directory contains database migration scripts for Supabase PostgreSQL.

## Core Tables Overview

### 1. `users`
Tracks authenticated developers signed in via Google OAuth.

| Column      | Type        | Constraints                  | Description                  |
|-------------|-------------|------------------------------|------------------------------|
| id          | UUID        | PRIMARY KEY, Auto-generated  | Unique user identifier       |
| email       | TEXT        | UNIQUE, NOT NULL             | User's email address         |
| name        | TEXT        | NOT NULL                     | User's display name          |
| avatar      | TEXT        | NULLABLE                     | Profile picture URL          |
| google_id   | TEXT        | UNIQUE, NOT NULL             | Google OAuth ID              |
| created_at  | TIMESTAMPTZ | DEFAULT NOW()                | Account creation timestamp   |
| updated_at  | TIMESTAMPTZ | DEFAULT NOW()                | Last update timestamp        |

### 2. `projects`
Workspaces registered by users to run autonomous coding workflows against local repositories.

| Column           | Type        | Constraints                 | Description                              |
|------------------|-------------|-----------------------------|------------------------------------------|
| id               | UUID        | PRIMARY KEY                 | Unique project identifier                |
| owner_id         | UUID        | REFERENCES users(id)        | Owning user                              |
| name             | TEXT        | NOT NULL                    | Project display name                     |
| description      | TEXT        | DEFAULT ''                  | Optional project description             |
| repository_path  | TEXT        | NULLABLE                    | Workspace filesystem path                |
| created_at       | TIMESTAMPTZ | DEFAULT NOW()                | Timestamp                                |
| updated_at       | TIMESTAMPTZ | DEFAULT NOW()                | Timestamp                                |

### 3. Knowledge & Embeddings (`project_documents`, `knowledge_chunks`)
Enables semantic codebase search using the PostgreSQL `pgvector` extension (1536-dimensional vectors).

### 4. Workflow Execution (`agent_runs`, `tasks`, `agent_actions`, `approvals`, `artifacts`)
- `agent_runs`: Stores overall workflow state (`planning`, `awaiting_approval`, `running`, `completed`, `failed`).
- `tasks`: Discrete implementation tasks with acceptance criteria and validation commands.
- `agent_actions`: Immutable audit trail of agent transitions, patches, and command outputs.
- `approvals`: Human-in-the-loop decisions (approved/rejected with reviewer notes).
- `artifacts`: Generated git diff patches and validation reports.

## Setup Instructions

Execute `database/schema.sql` in the Supabase SQL Editor to create all tables and indexes.
