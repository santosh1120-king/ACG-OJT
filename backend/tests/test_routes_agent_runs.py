"""Unit tests for backend/routes/agent_runs.py."""
import unittest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient
from services.jwt import get_current_user
from models.agent import AgentRunResponse, RunStatus
from main import app


class TestAgentRunsRoutes(unittest.TestCase):
    """Test agent run dispatch, retrieval, and approval routes."""

    def setUp(self):
        self.client = TestClient(app)
        app.dependency_overrides[get_current_user] = lambda: {"id": "test-user", "sub": "test-user"}

    def tearDown(self):
        app.dependency_overrides.clear()

    @patch("routes.agent_runs.workspace_service.resolve_repository")
    @patch("routes.agent_runs.orchestrator.start", new_callable=AsyncMock)
    def test_start_agent_run(self, mock_start, mock_resolve_repo):
        """Verify POST /agent-runs starts workflow."""
        mock_resolve_repo.return_value = "/resolved/workspace"
        mock_start.return_value = AgentRunResponse(
            id="run-start-1",
            status=RunStatus.PLANNING,
            current_agent="planner",
        )

        response = self.client.post(
            "/agent-runs",
            json={"requirement": "Add a new login verification test", "repository_path": "/workspace"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["id"], "run-start-1")

    @patch("routes.agent_runs.run_store.get")
    def test_get_agent_run_found(self, mock_get_run):
        """Verify GET /agent-runs/{id} returns run when found."""
        mock_get_run.return_value = AgentRunResponse(
            id="run-found",
            status=RunStatus.RUNNING,
            current_agent="coder",
        )

        response = self.client.get("/agent-runs/run-found")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], "run-found")

    @patch("routes.agent_runs.run_store.get", return_value=None)
    def test_get_agent_run_not_found(self, mock_get_run):
        """Verify GET /agent-runs/{id} returns 404 when missing."""
        response = self.client.get("/agent-runs/run-missing")
        self.assertEqual(response.status_code, 404)

    @patch("routes.agent_runs.run_store.get")
    @patch("routes.agent_runs.orchestrator.approve", new_callable=AsyncMock)
    def test_approve_agent_run_success(self, mock_approve, mock_get_run):
        """Verify POST /agent-runs/{id}/approval submits decision."""
        mock_get_run.return_value = AgentRunResponse(
            id="run-approve",
            status=RunStatus.AWAITING_APPROVAL,
            current_agent="orchestrator",
        )
        mock_approve.return_value = AgentRunResponse(
            id="run-approve",
            status=RunStatus.RUNNING,
            current_agent="coder",
            approval_state="approved",
        )

        response = self.client.post("/agent-runs/run-approve/approval", json={"approved": True, "notes": "Approved"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["approval_state"], "approved")


if __name__ == "__main__":
    unittest.main()

