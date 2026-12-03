"""System status and profile routes."""
from unittest.mock import AsyncMock, patch
from routes import system
from tests.base import ApiTestCase


class TestSystemRoutes(ApiTestCase):
    def setUp(self):
        super().setUp()
        system._cache.update(at=0.0, value=None)

    def test_status_reports_full_schema_and_provider(self):
        with patch("routes.system.orchestrator.executor.is_available", new=AsyncMock(return_value=True)), \
             patch("config.settings.gemini_api_key", ""), patch("config.settings.openai_api_key", "sk-test-123456"):
            data = self.client.get("/api/system/status", headers=self.as_user(self.alice)).json()
        self.assertTrue(data["database"]["reachable"])
        self.assertTrue(data["database"]["schema_ready"])
        self.assertEqual(data["database"]["missing_tables"], [])
        self.assertEqual(data["llm"]["provider"], "openai")
        self.assertTrue(data["docker"]["available"])
        self.assertNotIn("sk-test", str(data))

    def test_status_reports_missing_tables_like_the_live_database(self):
        for name in ("projects", "agent_runs", "tasks", "requirements"):
            del self.db.schema[name]
        with patch("routes.system.orchestrator.executor.is_available", new=AsyncMock(return_value=False)), \
             patch("config.settings.gemini_api_key", ""), patch("config.settings.openai_api_key", ""):
            data = self.client.get("/api/system/status", headers=self.as_user(self.alice)).json()
        self.assertFalse(data["database"]["schema_ready"])
        self.assertIn("projects", data["database"]["missing_tables"])
        self.assertEqual(data["llm"]["provider"], "none")
        self.assertFalse(data["docker"]["available"])

    def test_new_style_supabase_keys_are_classified(self):
        for key, role in (("sb_publishable_abc", "anon"), ("sb_secret_abc", "service_role"), ("not-a-key", "unknown")):
            with patch("config.settings.supabase_key", key):
                self.assertEqual(system.supabase_key_role(), role, key)

    def test_profile_name_can_be_updated_but_not_email(self):
        response = self.client.patch("/auth/me", json={"name": "  Alice B  ", "email": "evil@x.com"},
                                     headers=self.as_user(self.alice))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["name"], "Alice B")
        self.assertEqual(response.json()["email"], "alice@example.com")
        self.assertEqual(self.db.tables["users"][1]["name"], "Bob")

    def test_blank_profile_name_is_rejected(self):
        self.assertEqual(self.client.patch("/auth/me", json={"name": "   "}, headers=self.as_user(self.alice)).status_code, 422)

    def test_protected_routes_require_authentication(self):
        from main import app
        from services.jwt import get_current_user
        app.dependency_overrides.pop(get_current_user, None)
        for path in ("/api/projects", "/agent-runs", "/api/dashboard/summary", "/api/system/status", "/api/notifications"):
            self.assertIn(self.client.get(path).status_code, (401, 403), path)
