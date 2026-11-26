"""Unit tests for backend/routes/auth.py."""
import unittest
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi.testclient import TestClient
from main import app


class TestAuthRoutes(unittest.TestCase):
    """Test authentication and user profile endpoints."""

    def setUp(self):
        self.client = TestClient(app)

    @patch("routes.auth.verify_google_token", new_callable=AsyncMock)
    @patch("routes.auth.get_supabase")
    def test_google_login_existing_user(self, mock_get_supabase, mock_verify_google):
        """Verify Google login finds existing user and returns access token."""
        mock_verify_google.return_value = {
            "google_id": "g-123",
            "email": "user@example.com",
            "name": "User",
            "avatar": "pic.jpg",
        }

        mock_supabase = MagicMock()
        mock_table = MagicMock()
        mock_query = MagicMock()
        mock_resp = MagicMock()
        mock_resp.data = [{"id": "u-123", "email": "user@example.com", "name": "User", "avatar": "pic.jpg", "created_at": "2026-01-01"}]

        mock_get_supabase.return_value = mock_supabase
        mock_supabase.table.return_value = mock_table
        mock_table.select.return_value = mock_query
        mock_query.eq.return_value = mock_query
        mock_query.execute.return_value = mock_resp

        response = self.client.post("/auth/google?token=mock-token")
        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertIn("access_token", json_data)
        self.assertEqual(json_data["user"]["email"], "user@example.com")

    @patch("routes.auth.verify_google_token", new_callable=AsyncMock)
    def test_google_login_invalid_token(self, mock_verify_google):
        """Verify invalid Google token returns 401 Unauthorized."""
        mock_verify_google.side_effect = ValueError("Invalid Google token")
        response = self.client.post("/auth/google?token=bad-token")
        self.assertEqual(response.status_code, 401)

    def test_get_me_endpoint(self):
        """Verify /auth/me returns current user profile."""
        from routes.auth import get_current_user
        app.dependency_overrides[get_current_user] = lambda: {
            "id": "u-me",
            "email": "me@example.com",
            "name": "Myself",
            "avatar": None,
            "created_at": "2026-01-01",
        }

        response = self.client.get("/auth/me", headers={"Authorization": "Bearer mock-token"})
        app.dependency_overrides.clear()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["id"], "u-me")


if __name__ == "__main__":
    unittest.main()

