"""Unit tests for backend/main.py entrypoint and healthcheck."""
import unittest
from fastapi.testclient import TestClient
from main import app, root


class TestMainApp(unittest.IsolatedAsyncioTestCase):
    """Test cases for FastAPI main application and root endpoints."""

    def setUp(self):
        self.client = TestClient(app)

    async def test_root_direct_function(self):
        """Test root() function directly returns the expected message."""
        result = await root()
        self.assertEqual(result, {"message": "ACG OJT API is running"})

    def test_root_http_endpoint(self):
        """Test GET / via HTTP client returns 200 with expected JSON."""
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"message": "ACG OJT API is running"})

    def test_cors_middleware_configured(self):
        """Test that CORS middleware is added to the application."""
        middleware_names = [m.cls.__name__ for m in app.user_middleware]
        self.assertIn("CORSMiddleware", middleware_names)


if __name__ == "__main__":
    unittest.main()

