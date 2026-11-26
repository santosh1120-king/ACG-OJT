"""Unit tests for backend/services/google.py."""
import unittest
from unittest.mock import patch
from services.google import InsecureRequest, verify_google_token


class TestGoogleService(unittest.IsolatedAsyncioTestCase):
    """Test Google token verification and request adapter."""

    def test_insecure_request_disables_verification(self):
        """Verify InsecureRequest sets session.verify to False."""
        req = InsecureRequest()
        self.assertFalse(req.session.verify)

    @patch("google.oauth2.id_token.verify_oauth2_token")
    async def test_verify_google_token_success(self, mock_verify):
        """Verify valid Google token parses profile dictionary correctly."""
        mock_verify.return_value = {
            "sub": "google-12345",
            "email": "developer@example.com",
            "name": "Dev User",
            "picture": "https://example.com/avatar.jpg",
        }

        result = await verify_google_token("valid-google-jwt")
        self.assertEqual(result["google_id"], "google-12345")
        self.assertEqual(result["email"], "developer@example.com")
        self.assertEqual(result["name"], "Dev User")
        self.assertEqual(result["avatar"], "https://example.com/avatar.jpg")

    @patch("google.oauth2.id_token.verify_oauth2_token")
    async def test_verify_google_token_failure_raises_value_error(self, mock_verify):
        """Verify invalid token raises ValueError with error details."""
        mock_verify.side_effect = Exception("Token expired")

        with self.assertRaises(ValueError) as ctx:
            await verify_google_token("invalid-token")
        self.assertIn("Invalid Google token", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

