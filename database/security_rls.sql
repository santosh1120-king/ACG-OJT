-- ==============================================================================
-- ACG OJT - Row Level Security lock-down
--
-- !!  RUN THIS ONLY AFTER the backend is using the Supabase **service_role** key  !!
--     (Supabase dashboard -> Project Settings -> API -> "service_role" secret, set as
--      SUPABASE_KEY in backend/.env and restart the backend).
--
-- Why: the backend is the only thing that should talk to these tables. With RLS enabled and
-- no policies, the public anon/authenticated roles can read and write nothing, while the
-- service_role key (used only on the server) bypasses RLS.
--
-- Before this script, the `users` table allowed anyone holding the public anon key to read
-- every user's email and Google ID (policy "Allow reads" USING (true)).
--
-- Idempotent: safe to run more than once.
-- ==============================================================================

-- Remove the permissive policies created by the original backend/supabase_setup.sql.
DROP POLICY IF EXISTS "Allow inserts" ON users;
DROP POLICY IF EXISTS "Allow reads" ON users;
DROP POLICY IF EXISTS "Allow updates" ON users;

ALTER TABLE users              ENABLE ROW LEVEL SECURITY;
ALTER TABLE projects           ENABLE ROW LEVEL SECURITY;
ALTER TABLE requirements       ENABLE ROW LEVEL SECURITY;
ALTER TABLE project_documents  ENABLE ROW LEVEL SECURITY;
ALTER TABLE knowledge_chunks   ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_runs         ENABLE ROW LEVEL SECURITY;
ALTER TABLE tasks              ENABLE ROW LEVEL SECURITY;
ALTER TABLE agent_actions      ENABLE ROW LEVEL SECURITY;
ALTER TABLE approvals          ENABLE ROW LEVEL SECURITY;
ALTER TABLE artifacts          ENABLE ROW LEVEL SECURITY;
ALTER TABLE settings           ENABLE ROW LEVEL SECURITY;

-- Defence in depth: also remove the table privileges Supabase grants to the public roles by default.
REVOKE ALL ON users, projects, requirements, project_documents, knowledge_chunks, agent_runs,
              tasks, agent_actions, approvals, artifacts, settings
  FROM anon, authenticated;
