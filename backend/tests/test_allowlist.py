"""The optional sign-in allowlist."""
from unittest.mock import AsyncMock, patch
from main import app
from services.jwt import create_access_token, get_current_user
from tests.base import ApiTestCase

GOOGLE = {"google_id": "g-new", "email": "stranger@example.com", "name": "S", "avatar": None}


class TestAllowlist(ApiTestCase):
    def sign_in(self):
        with patch("routes.auth.verify_google_token", new=AsyncMock(return_value=GOOGLE)):
            return self.client.post("/auth/google", json={"token": "x"})

    def test_stranger_is_refused_and_not_stored(self):
        before = len(self.db.tables["users"])
        with patch("config.settings.allowed_emails", "alice@example.com"):
            self.assertEqual(self.sign_in().status_code, 403)
        self.assertEqual(len(self.db.tables["users"]), before)

    def test_listed_email_and_empty_list_are_accepted(self):
        for value in ("", " Stranger@Example.com , alice@example.com"):
            with patch("config.settings.allowed_emails", value):
                self.assertEqual(self.sign_in().status_code, 200, value)

    def test_existing_token_stops_working_when_removed_from_the_list(self):
        app.dependency_overrides.pop(get_current_user, None)
        headers = {"Authorization": f"Bearer {create_access_token({'user_id': self.bob['id']})}"}
        self.assertEqual(self.client.get("/auth/me", headers=headers).status_code, 200)
        with patch("config.settings.allowed_emails", "alice@example.com"):
            self.assertEqual(self.client.get("/auth/me", headers=headers).status_code, 403)
