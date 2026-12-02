"""Workspace file API: browsing, editing and the path-safety rules."""
from agent.orchestrator.state import run_store
from models.agent import AgentRunResponse, RunStatus
from tests.base import ApiTestCase


class TestWorkspaceRoutes(ApiTestCase):

    def setUp(self):
        super().setUp()
        self.project = self.make_project(self.alice, "Repo", files={
            "app.py": "print('hello')\n",
            "src/util.py": "def add(a, b):\n    return a + b\n",
            ".env": "SECRET=1\n",
            "node_modules/pkg/index.js": "module.exports = 1\n",
            "image.bin": "\x00\x01\x02binary",
        })
        self.base = f"/api/projects/{self.project['id']}/workspace"
        self.headers = self.as_user(self.alice)

    def test_tree_lists_files_and_hides_vendor_folders(self):
        data = self.client.get(f"{self.base}/tree", headers=self.headers).json()
        paths = {entry["path"] for entry in data["entries"]}
        self.assertIn("app.py", paths)
        self.assertIn("src", paths)
        self.assertIn("src/util.py", paths)
        self.assertFalse(any(path.startswith("node_modules") for path in paths))
        env = next(entry for entry in data["entries"] if entry["path"] == ".env")
        self.assertTrue(env["protected"])

    def test_read_file(self):
        data = self.client.get(f"{self.base}/file", params={"path": "src/util.py"}, headers=self.headers).json()
        self.assertIn("def add", data["content"])
        self.assertFalse(data["binary"])

    def test_read_binary_file_is_flagged_not_returned(self):
        data = self.client.get(f"{self.base}/file", params={"path": "image.bin"}, headers=self.headers).json()
        self.assertTrue(data["binary"])
        self.assertEqual(data["content"], "")

    def test_save_overwrites_existing_file_on_disk(self):
        response = self.client.put(f"{self.base}/file", json={"path": "app.py", "content": "print('changed')\n"}, headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual((self.root / "repo-alice" / "app.py").read_text(), "print('changed')\n")

    def test_save_does_not_create_missing_files(self):
        response = self.client.put(f"{self.base}/file", json={"path": "ghost.py", "content": "x"}, headers=self.headers)
        self.assertEqual(response.status_code, 404)

    def test_create_file_with_nested_folders_and_refuses_overwrite(self):
        created = self.client.post(f"{self.base}/file", json={"path": "pkg/new/module.py", "content": "x = 1\n"}, headers=self.headers)
        self.assertEqual(created.status_code, 201)
        self.assertTrue((self.root / "repo-alice" / "pkg" / "new" / "module.py").is_file())
        again = self.client.post(f"{self.base}/file", json={"path": "pkg/new/module.py", "content": "x = 2\n"}, headers=self.headers)
        self.assertEqual(again.status_code, 409)

    def test_delete_file(self):
        self.assertEqual(self.client.delete(f"{self.base}/file", params={"path": "app.py"}, headers=self.headers).status_code, 204)
        self.assertFalse((self.root / "repo-alice" / "app.py").exists())
        self.assertEqual(self.client.delete(f"{self.base}/file", params={"path": "app.py"}, headers=self.headers).status_code, 404)

    def test_path_traversal_is_rejected_everywhere(self):
        (self.root / "outside.txt").write_text("top secret")
        for method, kwargs in [
            ("get", {"params": {"path": "../outside.txt"}}),
            ("delete", {"params": {"path": "../outside.txt"}}),
            ("put", {"json": {"path": "../outside.txt", "content": "pwned"}}),
            ("post", {"json": {"path": "../../evil.txt", "content": "pwned"}}),
            ("get", {"params": {"path": "/etc/passwd"}}),
        ]:
            response = getattr(self.client, method)(f"{self.base}/file", headers=self.headers, **kwargs)
            self.assertIn(response.status_code, (403, 404, 422), f"{method} {kwargs}")
        self.assertEqual((self.root / "outside.txt").read_text(), "top secret")
        self.assertFalse((self.root / "evil.txt").exists())

    def test_protected_files_cannot_be_read_or_written(self):
        self.assertEqual(self.client.get(f"{self.base}/file", params={"path": ".env"}, headers=self.headers).status_code, 403)
        self.assertEqual(self.client.put(f"{self.base}/file", json={"path": ".env", "content": "x"}, headers=self.headers).status_code, 403)
        self.assertEqual(self.client.post(f"{self.base}/file", json={"path": ".git/config", "content": "x"}, headers=self.headers).status_code, 403)

    def test_other_user_cannot_access_workspace(self):
        other = self.as_user(self.bob)
        self.assertEqual(self.client.get(f"{self.base}/tree", headers=other).status_code, 404)
        self.assertEqual(self.client.get(f"{self.base}/file", params={"path": "app.py"}, headers=other).status_code, 404)
        self.assertEqual(self.client.delete(f"{self.base}/file", params={"path": "app.py"}, headers=other).status_code, 404)
        self.assertTrue((self.root / "repo-alice" / "app.py").exists())

    def test_edits_are_blocked_while_a_run_is_executing(self):
        run_store.put(AgentRunResponse(id="r1", status=RunStatus.RUNNING, current_agent="coder",
                                       project_id=self.project["id"], owner_id=self.alice["id"]))
        response = self.client.put(f"{self.base}/file", json={"path": "app.py", "content": "x"}, headers=self.headers)
        self.assertEqual(response.status_code, 409)

    def test_search_finds_lines_and_skips_secrets_and_vendor_code(self):
        (self.root / "repo-alice" / "node_modules" / "pkg" / "index.js").write_text("def add vendor")
        data = self.client.get(f"{self.base}/search", params={"q": "def add"}, headers=self.headers).json()
        self.assertEqual([item["path"] for item in data["results"]], ["src/util.py"])
        self.assertEqual(data["results"][0]["line"], 1)
        secret = self.client.get(f"{self.base}/search", params={"q": "SECRET"}, headers=self.headers).json()
        self.assertEqual(secret["results"], [])

    def test_search_requires_a_query(self):
        self.assertEqual(self.client.get(f"{self.base}/search", params={"q": "a"}, headers=self.headers).status_code, 422)
