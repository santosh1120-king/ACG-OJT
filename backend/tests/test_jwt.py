"""Unit tests for backend/services/jwt.py."""
import unittest
from unittest.mock import MagicMock, patch
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from services.jwt import create_access_token, decode_token, get_current_user


class TestJWTService(unittest.IsolatedAsyncioTestCase):
    """Test JWT creation, validation, and user resolution."""

    def test_create_and_decode_token(self):
        """Verify tokens encoded with create_access_token can be successfully decoded."""
        payload = {"user_id": "usr-123"}
        token = create_access_token(payload)
        self.assertIsInstance(token, str)

        decoded = decode_token(token)
        self.assertEqual(decoded["user_id"], "usr-123")
        self.assertIn("exp", decoded)

    def test_decode_invalid_token_raises_401(self):
        """Verify invalid or tampered token raises HTTP 401."""
        with self.assertRaises(HTTPException) as ctx:
            decode_token("invalid.token.structure")
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "Invalid or expired token")

    @patch("services.jwt.get_supabase")
    async def test_get_current_user_success(self, mock_get_supabase):
        """Verify get_current_user retrieves user record matching user_id in token."""
        mock_client = MagicMock()
        mock_table = MagicMock()
        mock_query = MagicMock()
        mock_resp = MagicMock()
        mock_resp.data = [{"id": "usr-123", "email": "test@example.com", "name": "Test User"}]

        mock_get_supabase.return_value = mock_client
        mock_client.table.return_value = mock_table
        mock_table.select.return_value = mock_query
        mock_query.eq.return_value = mock_query
        mock_query.execute.return_value = mock_resp

        token = create_access_token({"user_id": "usr-123"})
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        user = await get_current_user(credentials)
        self.assertEqual(user["id"], "usr-123")
        self.assertEqual(user["email"], "test@example.com")

    @patch("services.jwt.get_supabase")
    async def test_get_current_user_not_found(self, mock_get_supabase):
        """Verify get_current_user raises 401 if user does not exist in database."""
        mock_client = MagicMock()
        mock_table = MagicMock()
        mock_query = MagicMock()
        mock_resp = MagicMock()
        mock_resp.data = []

        mock_get_supabase.return_value = mock_client
        mock_client.table.return_value = mock_table
        mock_table.select.return_value = mock_query
        mock_query.eq.return_value = mock_query
        mock_query.execute.return_value = mock_resp

        token = create_access_token({"user_id": "missing-user"})
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        with self.assertRaises(HTTPException) as ctx:
            await get_current_user(credentials)
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(ctx.exception.detail, "User not found")


if __name__ == "__main__":
    unittest.main()

