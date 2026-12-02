"""Shared fixtures for API tests: a fake Supabase, a temporary workspace root, and two users."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi import Request
from fastapi.testclient import TestClient
from agent.orchestrator.state import run_store
from config import settings
from main import app
from services.jwt import get_current_user
from tests.fake_postgrest import FakePostgrest


class ApiTestCase(unittest.TestCase):
    """Base class: each test gets an empty fake database, an empty workspace root and users Alice and Bob."""

    def setUp(self):
        self.db = FakePostgrest()
        self._uninstall = self.db.install()
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self._patches = [
            patch.object(settings, "agent_workspace_root", str(self.root)),
            patch.object(settings, "agent_workspace", str(self.root)),
        ]
        for patcher in self._patches:
            patcher.start()
        run_store.runs.clear()
        run_store.events.clear()
        self.alice = self.db.seed("users", email="alice@example.com", name="Alice", google_id="g-alice")
        self.bob = self.db.seed("users", email="bob@example.com", name="Bob", google_id="g-bob")
        # The signed-in user is chosen per request with the X-Test-User header.
        app.dependency_overrides[get_current_user] = self._user_from_header
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        for patcher in self._patches:
            patcher.stop()
        self._uninstall()
        self._tmp.cleanup()
        run_store.runs.clear()
        run_store.events.clear()

    @staticmethod
    async def _user_from_header(request: Request) -> dict:
        return {"id": request.headers["x-test-user"], "sub": request.headers["x-test-user"]}

    def as_user(self, user: dict) -> dict:
        """Headers that make the next request act as the given user."""
        return {"x-test-user": user["id"]}

    def make_repo(self, name: str, files: dict[str, str] | None = None) -> Path:
        """Create a repository folder inside the workspace root."""
        repository = self.root / name
        repository.mkdir(parents=True, exist_ok=True)
        for relative, content in (files or {}).items():
            target = repository / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        return repository

    def make_project(self, user: dict, name: str = "Demo", files: dict[str, str] | None = None) -> dict:
        """Create a project through the API, with a fresh repository folder."""
        repository = self.make_repo(f"{name.lower().replace(' ', '-')}-{user['name'].lower()}", files or {"app.py": "print('hi')\n"})
        response = self.client.post("/api/projects", json={"name": name, "repository_path": str(repository)},
                                    headers=self.as_user(user))
        assert response.status_code == 201, response.text
        return response.json()
