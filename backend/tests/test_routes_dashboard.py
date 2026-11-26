"""Unit tests for backend/routes/dashboard.py."""
import unittest
from unittest.mock import patch, MagicMock
from fastapi import HTTPException
from fastapi.testclient import TestClient
from services.jwt import get_current_user
from models.agent import AgentRunResponse, RunStatus
from main import app


class TestDashboardRoutes(unittest.TestCase):
    """Test dashboard data endpoints: projects, active runs, approvals, errors, activity."""

    def setUp(self):
        self.client = TestClient(app)
        app.dependency_overrides[get_current_user] = lambda: {"id": "usr-dash", "sub": "usr-dash"}

    def tearDown(self):
        app.dependency_overrides.clear()

    @patch("routes.dashboard.get_supabase")
    def test_get_projects_returns_list(self, mock_get_supabase):
        """Verify GET /api/projects returns projects from database."""
        mock_client = MagicMock()
        mock_resp = MagicMock(data=[{"id": "p-1", "name": "Project 1"}])
        mock_client.table.return_value.select.return_value.eq.return_value.execute.return_value = mock_resp
        mock_get_supabase.return_value = mock_client

        response = self.client.get("/api/projects")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)

    @patch("routes.dashboard.workspace_service.resolve_repository", return_value="/workspace/p-new")
    @patch("routes.dashboard.get_supabase")
    def test_create_project(self, mock_get_supabase, mock_resolve):
        """Verify POST /api/projects creates a new project."""
        mock_client = MagicMock()
        mock_resp = MagicMock(data=[{"id": "p-new", "name": "New Project", "repository_path": "/workspace/p-new"}])
        mock_client.table.return_value.insert.return_value.execute.return_value = mock_resp
        mock_get_supabase.return_value = mock_client

        response = self.client.post("/api/projects", json={"name": "New Project", "repository_path": "/workspace/p-new"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "New Project")

    @patch("routes.dashboard.workspace_service.resolve_repository")
    def test_create_project_returns_invalid_workspace_detail(self, mock_resolve):
        """Verify an invalid repository path reaches the UI as a validation error."""
        mock_resolve.side_effect = HTTPException(
            status_code=422,
            detail="Repository workspace does not exist or is not a directory.",
        )

        response = self.client.post("/api/projects", json={"name": "New Project", "repository_path": "/missing"})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"], "Repository workspace does not exist or is not a directory.")

    def test_health_check(self):
        """Verify deployment platforms can check the API without authentication."""
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    @patch("routes.dashboard.run_store.runs", {
        "run-1": AgentRunResponse(id="run-1", status=RunStatus.RUNNING, current_agent="coder"),
        "run-2": AgentRunResponse(id="run-2", status=RunStatus.AWAITING_APPROVAL, current_agent="orchestrator"),
        "run-3": AgentRunResponse(id="run-3", status=RunStatus.FAILED, current_agent="validator"),
    })
    def test_get_active_runs_filters_correctly(self):
        """Verify GET /api/runs/active returns only active runs."""
        response = self.client.get("/api/runs/active")
        self.assertEqual(response.status_code, 200)
        run_ids = [r["id"] for r in response.json()]
        self.assertIn("run-1", run_ids)
        self.assertIn("run-2", run_ids)
        self.assertNotIn("run-3", run_ids)

    @patch("routes.dashboard.run_store.runs", {
        "run-app": AgentRunResponse(id="run-app", status=RunStatus.AWAITING_APPROVAL, current_agent="orchestrator"),
        "run-other": AgentRunResponse(id="run-other", status=RunStatus.RUNNING, current_agent="coder"),
    })
    def test_get_pending_approvals(self):
        """Verify GET /api/approvals/pending returns only runs awaiting approval."""
        response = self.client.get("/api/approvals/pending")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["id"], "run-app")

    @patch("routes.dashboard.run_store.runs", {
        "run-fail": AgentRunResponse(id="run-fail", status=RunStatus.FAILED, current_agent="validator"),
    })
    def test_get_recent_errors(self):
        """Verify GET /api/errors/recent returns failed runs."""
        response = self.client.get("/api/errors/recent")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()), 1)
        self.assertEqual(response.json()[0]["id"], "run-fail")


if __name__ == "__main__":
    unittest.main()

