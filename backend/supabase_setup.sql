-- DEPRECATED: superseded by database/schema.sql (idempotent). Do not run this first: the permissive
-- policies below are removed by database/security_rls.sql. See database/README.md.

-- ==============================================================================
-- ACG OJT - Minimal Supabase Authentication & Users Setup Script
--
-- This script sets up the primary `users` table for Google OAuth authentication,
-- along with UUID generation, performance indexes, Row Level Security (RLS),
-- and an automated trigger to keep `updated_at` timestamps fresh.
--
-- Execution: Run this in the Supabase SQL Editor during initial onboarding.
-- Then execute `database/schema.sql` for the complete autonomous agent tables.
-- ==============================================================================

-- 1. Enable the UUID generation extension to create primary keys automatically.
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ==============================================================================
-- USERS TABLE
-- Stores Google OAuth profile credentials and account creation dates.
-- ==============================================================================
CREATE TABLE IF NOT EXISTS users (
  id UUID DEFAULT uuid_generate_v4() PRIMARY KEY,  -- Unique internal identifier
  email TEXT UNIQUE NOT NULL,                       -- Verified email address from Google
  name TEXT NOT NULL,                              -- User's display name
  avatar TEXT,                                     -- Optional URL to user's profile avatar
  google_id TEXT UNIQUE NOT NULL,                  -- Google 'sub' claim identifying this account
  created_at TIMESTAMPTZ DEFAULT NOW(),            -- Timestamp when user first logged in
  updated_at TIMESTAMPTZ DEFAULT NOW()             -- Timestamp when user record was last modified
);

-- Indexes for high-throughput lookup during authentication requests.
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_users_google_id ON users(google_id);

-- ==============================================================================
-- ROW LEVEL SECURITY (RLS)
-- Protects user records while allowing backend service operations.
-- ==============================================================================
ALTER TABLE users ENABLE ROW LEVEL SECURITY;

-- Allow inserts during new user registration via the backend API.
CREATE POLICY "Allow inserts" ON users
  FOR INSERT WITH CHECK (true);

-- Allow authenticated reads to verify profiles and look up users by token ID.
CREATE POLICY "Allow reads" ON users
  FOR SELECT USING (true);

-- Allow updates for user profile modifications.
CREATE POLICY "Allow updates" ON users
  FOR UPDATE USING (true);

-- ==============================================================================
-- TRIGGER: Automatically update the updated_at timestamp on row modification
-- ==============================================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Attach trigger to run before any update to the users table.
CREATE TRIGGER update_users_updated_at
  BEFORE UPDATE ON users
  FOR EACH ROW
  EXECUTE FUNCTION update_updated_at_column();

-- Run `database/schema.sql` after this script to provision the autonomous-agent tables.
