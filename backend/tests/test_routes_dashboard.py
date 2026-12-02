"""Dashboard endpoints: every number must be real and scoped to the signed-in user."""
from starlette.websockets import WebSocketDisconnect
from agent.orchestrator.state import run_store
from models.agent import AgentEvent, AgentRunResponse, RunStatus, TaskPlanItem, TaskStatus
from services.jwt import create_access_token
from tests.base import ApiTestCase


class TestDashboardRoutes(ApiTestCase):

    def setUp(self):
        super().setUp()
        self.alice_project = self.make_project(self.alice, "Alpha")
        self.bob_project = self.make_project(self.bob, "Beta")

    def add_run(self, run_id, user, project, status, tasks=None, **extra):
        run = AgentRunResponse(id=run_id, status=status, current_agent="coder", project_id=project["id"], owner_id=user["id"],
                               requirement="Build the thing", tasks=tasks or [], **extra)
        run_store.put(run)
        return run

    def test_summary_counts_only_the_users_runs(self):
        passed = TaskPlanItem(task_id="t1", title="a", description="b", status=TaskStatus.PASSED)
        pending = TaskPlanItem(task_id="t2", title="a", description="b")
        self.add_run("a1", self.alice, self.alice_project, RunStatus.RUNNING, [passed, pending], retry_count=1)
        self.add_run("a2", self.alice, self.alice_project, RunStatus.AWAITING_APPROVAL, [pending])
        self.add_run("a3", self.alice, self.alice_project, RunStatus.FAILED)
        self.add_run("b1", self.bob, self.bob_project, RunStatus.RUNNING, [passed, passed])
        summary = self.client.get("/api/dashboard/summary", headers=self.as_user(self.alice)).json()
        self.assertEqual(summary["projects"], 1)
        self.assertEqual(summary["runs_total"], 3)
        self.assertEqual(summary["active_runs"], 2)
        self.assertEqual(summary["awaiting_approval"], 1)
        self.assertEqual(summary["failed_runs"], 1)
        self.assertEqual(summary["tasks_total"], 3)
        self.assertEqual(summary["tasks_completed"], 1)
        self.assertEqual(summary["retries"], 1)

    def test_empty_account_has_zeroes_not_fake_numbers(self):
        carol = self.db.seed("users", email="c@x.com", name="Carol", google_id="g-carol")
        summary = self.client.get("/api/dashboard/summary", headers=self.as_user(carol)).json()
        self.assertTrue(all(value == 0 for value in summary.values()))

    def test_active_runs_and_approvals_are_not_shared_between_users(self):
        self.add_run("a1", self.alice, self.alice_project, RunStatus.RUNNING)
        self.add_run("a2", self.alice, self.alice_project, RunStatus.AWAITING_APPROVAL)
        self.add_run("b1", self.bob, self.bob_project, RunStatus.AWAITING_APPROVAL)
        active_ids = {run["id"] for run in self.client.get("/api/runs/active", headers=self.as_user(self.alice)).json()}
        self.assertEqual(active_ids, {"a1", "a2"})
        pending = self.client.get("/api/approvals/pending", headers=self.as_user(self.alice)).json()
        self.assertEqual([item["id"] for item in pending], ["a2"])
        self.assertEqual(pending[0]["project_name"], "Alpha")
        self.assertEqual(len(pending[0]["tasks"]), 0)

    def test_errors_only_include_the_users_failed_runs(self):
        self.add_run("a1", self.alice, self.alice_project, RunStatus.FAILED, error="Docker is unavailable")
        self.add_run("b1", self.bob, self.bob_project, RunStatus.FAILED, error="bob problem")
        errors = self.client.get("/api/errors/recent", headers=self.as_user(self.alice)).json()
        self.assertEqual([item["id"] for item in errors], ["a1"])
        self.assertEqual(errors[0]["message"], "Docker is unavailable")

    def test_activity_is_scoped_and_not_empty(self):
        """Regression: the old query used .order()/.limit(), which did not exist, so activity was always empty."""
        self.add_run("a1", self.alice, self.alice_project, RunStatus.RUNNING)
        self.add_run("b1", self.bob, self.bob_project, RunStatus.RUNNING)
        run_store.add_event(AgentEvent(run_id="a1", event_type="TASK_STARTED", agent="orchestrator", message="Alice event"))
        run_store.add_event(AgentEvent(run_id="b1", event_type="TASK_STARTED", agent="orchestrator", message="Bob event"))
        messages = [item["message"] for item in self.client.get("/api/activity/recent", headers=self.as_user(self.alice)).json()]
        self.assertEqual(messages, ["Alice event"])

    def test_activity_includes_stored_history_for_runs_not_in_memory(self):
        run = self.db.seed("agent_runs", project_id=self.alice_project["id"], owner_id=self.alice["id"],
                           requirement="old", status="completed", current_agent="reviewer")
        self.db.seed("agent_actions", agent_run_id=run["id"], agent="reviewer", action_type="RUN_COMPLETED",
                     result={"id": "e1", "event_type": "RUN_COMPLETED", "message": "Stored event"})
        messages = [item["message"] for item in self.client.get("/api/activity/recent", headers=self.as_user(self.alice)).json()]
        self.assertEqual(messages, ["Stored event"])

    def test_notifications_list_approvals_and_failures(self):
        self.add_run("a1", self.alice, self.alice_project, RunStatus.AWAITING_APPROVAL)
        self.add_run("a2", self.alice, self.alice_project, RunStatus.FAILED, error="boom")
        kinds = {item["kind"] for item in self.client.get("/api/notifications", headers=self.as_user(self.alice)).json()}
        self.assertEqual(kinds, {"approval", "failure"})
        self.assertEqual(self.client.get("/api/notifications", headers=self.as_user(self.bob)).json(), [])

    def test_dashboard_websocket_requires_a_valid_token(self):
        for url in ("/api/ws/dashboard/events", "/api/ws/dashboard/events?token=nope"):
            with self.assertRaises(WebSocketDisconnect):
                with self.client.websocket_connect(url):
                    pass

    def test_dashboard_websocket_accepts_valid_token(self):
        token = create_access_token({"user_id": self.alice["id"]})
        with self.client.websocket_connect(f"/api/ws/dashboard/events?token={token}") as socket:
            socket.close()
