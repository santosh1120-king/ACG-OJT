"""Project CRUD and ownership rules."""
from agent.orchestrator.state import run_store
from models.agent import AgentRunResponse, RunStatus
from tests.base import ApiTestCase


class TestProjectRoutes(ApiTestCase):

    def test_create_and_list_only_own_projects(self):
        mine = self.make_project(self.alice, "Alpha")
        self.make_project(self.bob, "Beta")
        listed = self.client.get("/api/projects", headers=self.as_user(self.alice)).json()
        self.assertEqual([item["id"] for item in listed], [mine["id"]])
        self.assertEqual(listed[0]["run_count"], 0)
        self.assertIsNone(listed[0]["last_run_status"])

    def test_repository_must_be_inside_workspace_root(self):
        response = self.client.post("/api/projects", json={"name": "Escape", "repository_path": str(self.root.parent)},
                                    headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 422)
        self.assertIn("outside", response.json()["detail"])

    def test_repository_must_exist(self):
        response = self.client.post("/api/projects", json={"name": "Missing", "repository_path": str(self.root / "nope")},
                                    headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 422)

    def test_cannot_claim_a_repository_used_by_another_account(self):
        shared = self.make_repo("shared")
        first = self.client.post("/api/projects", json={"name": "A", "repository_path": str(shared)}, headers=self.as_user(self.alice))
        self.assertEqual(first.status_code, 201)
        second = self.client.post("/api/projects", json={"name": "B", "repository_path": str(shared)}, headers=self.as_user(self.bob))
        self.assertEqual(second.status_code, 409)
        # A nested folder of someone else's repository is also refused.
        nested = self.make_repo("shared/inner")
        third = self.client.post("/api/projects", json={"name": "C", "repository_path": str(nested)}, headers=self.as_user(self.bob))
        self.assertEqual(third.status_code, 409)

    def test_get_other_users_project_is_404(self):
        project = self.make_project(self.alice)
        self.assertEqual(self.client.get(f"/api/projects/{project['id']}", headers=self.as_user(self.alice)).status_code, 200)
        self.assertEqual(self.client.get(f"/api/projects/{project['id']}", headers=self.as_user(self.bob)).status_code, 404)

    def test_update_project(self):
        project = self.make_project(self.alice)
        response = self.client.put(f"/api/projects/{project['id']}", json={"name": "Renamed", "description": "New"},
                                   headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Renamed")
        self.assertEqual(self.client.get(f"/api/projects/{project['id']}", headers=self.as_user(self.alice)).json()["description"], "New")

    def test_update_other_users_project_is_404_and_changes_nothing(self):
        project = self.make_project(self.alice, "Alpha")
        response = self.client.put(f"/api/projects/{project['id']}", json={"name": "Hacked"}, headers=self.as_user(self.bob))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.db.tables["projects"][0]["name"], "Alpha")

    def test_delete_project_removes_it_and_its_runs(self):
        project = self.make_project(self.alice)
        run = self.db.seed("agent_runs", project_id=project["id"], owner_id=self.alice["id"], requirement="x" * 12,
                           status="completed", current_agent="reviewer")
        self.db.seed("tasks", agent_run_id=run["id"], task_id="task-1", title="t", description="d",
                     estimated_complexity="low")
        response = self.client.delete(f"/api/projects/{project['id']}", headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.db.tables["projects"], [])
        self.assertEqual(self.db.tables["agent_runs"], [])
        self.assertEqual(self.db.tables["tasks"], [])

    def test_delete_other_users_project_is_404(self):
        project = self.make_project(self.alice)
        self.assertEqual(self.client.delete(f"/api/projects/{project['id']}", headers=self.as_user(self.bob)).status_code, 404)
        self.assertEqual(len(self.db.tables["projects"]), 1)

    def test_delete_refused_while_run_is_in_progress(self):
        project = self.make_project(self.alice)
        run_store.put(AgentRunResponse(id="live", status=RunStatus.RUNNING, current_agent="coder",
                                       project_id=project["id"], owner_id=self.alice["id"]))
        response = self.client.delete(f"/api/projects/{project['id']}", headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 409)

    def test_filter_values_cannot_inject_extra_conditions(self):
        """A crafted id must not widen the query (PostgREST filter injection)."""
        self.make_project(self.alice, "Alpha")
        response = self.client.get("/api/projects/x%26owner_id%3Dneq.nobody", headers=self.as_user(self.bob))
        self.assertEqual(response.status_code, 404)

    def test_missing_table_gives_actionable_error(self):
        del self.db.schema["projects"]
        response = self.client.get("/api/projects", headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 503)
        self.assertIn("schema.sql", response.json()["detail"])
