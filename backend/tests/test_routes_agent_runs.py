"""Agent-run routes: starting, reading, listing, approving and streaming, with ownership enforced."""
from unittest.mock import AsyncMock, patch
from starlette.websockets import WebSocketDisconnect
from agent.orchestrator.state import run_store
from models.agent import AgentEvent, AgentRunResponse, RunStatus, TaskPlanItem
from services.jwt import create_access_token
from tests.base import ApiTestCase


class TestAgentRunRoutes(ApiTestCase):

    def setUp(self):
        super().setUp()
        self.project = self.make_project(self.alice, "Repo")
        self.headers = self.as_user(self.alice)

    def live_run(self, run_id="run-1", owner=None, status=RunStatus.AWAITING_APPROVAL, **extra) -> AgentRunResponse:
        run = AgentRunResponse(id=run_id, status=status, current_agent="orchestrator", project_id=self.project["id"],
                               owner_id=(owner or self.alice)["id"], requirement="Add a login page",
                               repository_path=self.project["repository_path"],
                               tasks=[TaskPlanItem(task_id="task-1", title="T", description="D")], **extra)
        run_store.put(run)
        return run

    # ----- start ---------------------------------------------------------------------------

    def test_start_uses_the_projects_repository_not_the_clients(self):
        started = AgentRunResponse(id="new", status=RunStatus.PLANNING, current_agent="planner")
        with patch("routes.agent_runs.orchestrator.start", new_callable=AsyncMock, return_value=started) as mock_start:
            response = self.client.post("/agent-runs", headers=self.headers, json={
                "requirement": "Add a new login verification test", "project_id": self.project["id"],
                "repository_path": str(self.root),  # a hostile client-supplied path must be ignored
            })
        self.assertEqual(response.status_code, 201)
        request = mock_start.call_args.args[0]
        self.assertEqual(request.repository_path, self.project["repository_path"])
        self.assertEqual(mock_start.call_args.kwargs["owner_id"], self.alice["id"])

    def test_start_requires_a_project(self):
        response = self.client.post("/agent-runs", headers=self.headers, json={"requirement": "Add a new login verification test"})
        self.assertEqual(response.status_code, 422)

    def test_cannot_start_a_run_in_another_users_project(self):
        with patch("routes.agent_runs.orchestrator.start", new_callable=AsyncMock) as mock_start:
            response = self.client.post("/agent-runs", headers=self.as_user(self.bob), json={
                "requirement": "Add a new login verification test", "project_id": self.project["id"]})
        self.assertEqual(response.status_code, 404)
        mock_start.assert_not_called()

    # ----- read / list ---------------------------------------------------------------------

    def test_owner_can_read_run_others_get_404(self):
        self.live_run()
        self.assertEqual(self.client.get("/agent-runs/run-1", headers=self.headers).status_code, 200)
        self.assertEqual(self.client.get("/agent-runs/run-1", headers=self.as_user(self.bob)).status_code, 404)

    def test_run_without_owner_is_not_readable_by_anyone(self):
        run_store.put(AgentRunResponse(id="orphan", status=RunStatus.RUNNING, current_agent="coder"))
        self.assertEqual(self.client.get("/agent-runs/orphan", headers=self.headers).status_code, 404)

    def test_unknown_run_is_404(self):
        self.assertEqual(self.client.get("/agent-runs/missing", headers=self.headers).status_code, 404)

    def test_owner_id_is_never_serialized(self):
        self.live_run()
        self.assertNotIn("owner_id", self.client.get("/agent-runs/run-1", headers=self.headers).json())

    def test_stored_run_is_rebuilt_after_restart(self):
        row = self.db.seed("agent_runs", id="stored-1", project_id=self.project["id"], owner_id=self.alice["id"],
                           requirement="Add a login page", status="failed", current_agent="orchestrator",
                           error="The server restarted while this run was in progress.")
        self.db.seed("tasks", agent_run_id=row["id"], task_id="task-1", title="T", description="D",
                     estimated_complexity="low", status="passed")
        body = self.client.get("/agent-runs/stored-1", headers=self.headers).json()
        self.assertEqual(body["status"], "failed")
        self.assertEqual(body["tasks"][0]["status"], "passed")
        self.assertEqual(self.client.get("/agent-runs/stored-1", headers=self.as_user(self.bob)).status_code, 404)

    def test_list_merges_live_and_stored_runs_for_owner_only(self):
        self.live_run("live-1")
        self.db.seed("agent_runs", id="stored-1", project_id=self.project["id"], owner_id=self.alice["id"],
                     requirement="Old work", status="completed", current_agent="reviewer")
        bob_project = self.make_project(self.bob, "Bobs")
        self.db.seed("agent_runs", id="bobs-run", project_id=bob_project["id"], owner_id=self.bob["id"],
                     requirement="Bob secret", status="completed", current_agent="reviewer")
        ids = {run["id"] for run in self.client.get("/agent-runs", headers=self.headers).json()}
        self.assertEqual(ids, {"live-1", "stored-1"})

    def test_list_filters_by_status(self):
        self.live_run("a", status=RunStatus.FAILED)
        self.live_run("b", status=RunStatus.COMPLETED)
        ids = [run["id"] for run in self.client.get("/agent-runs", params={"status": "failed"}, headers=self.headers).json()]
        self.assertEqual(ids, ["a"])

    # ----- approval ------------------------------------------------------------------------

    def test_approval_is_forwarded_for_owner(self):
        run = self.live_run()
        with patch("routes.agent_runs.orchestrator.approve", new_callable=AsyncMock, return_value=run) as mock_approve:
            response = self.client.post("/agent-runs/run-1/approval", headers=self.headers, json={"approved": True, "notes": "ok"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(mock_approve.call_args.args[1].approved)

    def test_other_user_cannot_approve(self):
        self.live_run()
        with patch("routes.agent_runs.orchestrator.approve", new_callable=AsyncMock) as mock_approve:
            response = self.client.post("/agent-runs/run-1/approval", headers=self.as_user(self.bob), json={"approved": True})
        self.assertEqual(response.status_code, 404)
        mock_approve.assert_not_called()

    def test_request_changes_requires_notes(self):
        self.live_run()
        response = self.client.post("/agent-runs/run-1/approval", headers=self.headers, json={"request_changes": True})
        self.assertEqual(response.status_code, 422)

    def test_approval_conflict_when_not_awaiting(self):
        self.live_run()
        with patch("routes.agent_runs.orchestrator.approve", new_callable=AsyncMock, return_value=None):
            response = self.client.post("/agent-runs/run-1/approval", headers=self.headers, json={"approved": True})
        self.assertEqual(response.status_code, 409)

    def test_cannot_approve_while_another_run_is_executing_in_the_project(self):
        self.live_run("running-run", status=RunStatus.RUNNING)
        self.live_run("waiting-run")
        with patch("routes.agent_runs.orchestrator.approve", new_callable=AsyncMock) as mock_approve:
            response = self.client.post("/agent-runs/waiting-run/approval", headers=self.headers, json={"approved": True})
        self.assertEqual(response.status_code, 409)
        mock_approve.assert_not_called()

    # ----- events --------------------------------------------------------------------------

    def test_event_history_and_websocket_replay(self):
        self.live_run()
        run_store.add_event(AgentEvent(run_id="run-1", event_type="PLAN_GENERATED", agent="planner", message="Plan ready"))
        history = self.client.get("/agent-runs/run-1/events/history", headers=self.headers).json()
        self.assertEqual(history[0]["event_type"], "PLAN_GENERATED")
        self.assertTrue(history[0]["id"])
        self.assertEqual(self.client.get("/agent-runs/run-1/events/history", headers=self.as_user(self.bob)).status_code, 404)

        token = create_access_token({"user_id": self.alice["id"]})
        with self.client.websocket_connect(f"/agent-runs/run-1/events?token={token}") as socket:
            replayed = socket.receive_json()
        self.assertEqual(replayed["message"], "Plan ready")

    def test_websocket_rejects_non_owner_and_missing_token(self):
        self.live_run()
        bob_token = create_access_token({"user_id": self.bob["id"]})
        for url in (f"/agent-runs/run-1/events?token={bob_token}", "/agent-runs/run-1/events", "/agent-runs/run-1/events?token=garbage"):
            with self.assertRaises(WebSocketDisconnect):
                with self.client.websocket_connect(url):
                    pass
