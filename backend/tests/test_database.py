"""Unit tests for backend/database.py."""
import unittest
from unittest.mock import MagicMock, patch
from database import SupabaseClient, SupabaseTable, SupabaseResponse, get_supabase


class TestDatabase(unittest.TestCase):
    """Test Supabase query builder and HTTP adapter."""

    def test_supabase_client_init(self):
        """Verify SupabaseClient sets url, key, and auth headers."""
        client = SupabaseClient()
        self.assertIn("apikey", client.headers)
        self.assertIn("Authorization", client.headers)
        self.assertEqual(client.headers["Content-Type"], "application/json")

    def test_client_table_factory(self):
        """Verify client.table() returns a SupabaseTable instance."""
        client = SupabaseClient()
        table = client.table("projects")
        self.assertIsInstance(table, SupabaseTable)
        self.assertEqual(table.table_name, "projects")

    def test_table_query_builder_chaining(self):
        """Verify chainable query builder methods: select, eq, insert, update."""
        table = SupabaseTable("http://localhost", "key", {}, "test_table")
        chained = table.select("id, name").eq("status", "active")
        self.assertEqual(chained._select, "id, name")
        self.assertIn("status=eq.active", chained._filters)

        table.insert({"name": "Test"})
        self.assertEqual(table._insert_data, {"name": "Test"})

        table.update({"name": "Updated"})
        self.assertEqual(table._update_data, {"name": "Updated"})

    @patch("database._http")
    def test_table_execute_select(self, mock_http):
        mock_get = mock_http.return_value.get
        """Verify table.execute() runs select when no insert/update data exists."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = [{"id": "1", "name": "Item"}]
        mock_get.return_value = mock_resp

        table = SupabaseTable("http://localhost", "key", {}, "items")
        table.select("id").eq("active", "true")
        result = table.execute()

        self.assertIsInstance(result, SupabaseResponse)
        self.assertEqual(result.data, [{"id": "1", "name": "Item"}])
        mock_get.assert_called_once()
        self.assertIn("select=id", mock_get.call_args[0][0])
        self.assertIn("active=eq.true", mock_get.call_args[0][0])

    @patch("database._http")
    def test_table_execute_insert(self, mock_http):
        mock_post = mock_http.return_value.post
        """Verify table.execute() routes to insert when _insert_data is set."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = [{"id": "new-id"}]
        mock_post.return_value = mock_resp

        table = SupabaseTable("http://localhost", "key", {"apikey": "k"}, "items")
        table.insert({"title": "New"})
        result = table.execute()

        self.assertEqual(result.data, [{"id": "new-id"}])
        mock_post.assert_called_once()
        self.assertEqual(mock_post.call_args[1]["json"], {"title": "New"})
        self.assertEqual(mock_post.call_args[1]["headers"]["Prefer"], "return=representation")

    @patch("database._http")
    def test_table_execute_update(self, mock_http):
        mock_patch = mock_http.return_value.patch
        """Verify table.execute() routes to update when _update_data is set."""
        mock_resp = MagicMock()
        mock_resp.json.return_value = [{"id": "1", "status": "done"}]
        mock_patch.return_value = mock_resp

        table = SupabaseTable("http://localhost", "key", {"apikey": "k"}, "items")
        table.update({"status": "done"}).eq("id", "1")
        result = table.execute()

        self.assertEqual(result.data, [{"id": "1", "status": "done"}])
        mock_patch.assert_called_once()
        self.assertEqual(mock_patch.call_args[1]["json"], {"status": "done"})

    def test_get_supabase_returns_singleton(self):
        """Verify get_supabase returns the singleton instance."""
        client1 = get_supabase()
        client2 = get_supabase()
        self.assertIs(client1, client2)


if __name__ == "__main__":
    unittest.main()

