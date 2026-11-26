"""Unit tests for backend/agent/rag/retrieval.py."""
import unittest
import tempfile
from pathlib import Path
from agent.rag.retrieval import ProjectRetriever, RetrievedChunk


class TestProjectRetriever(unittest.TestCase):
    """Test codebase context retrieval, secret filtering, and chunk scoring."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.repo_dir = Path(self.temp_dir.name)
        self.retriever = ProjectRetriever()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_retrieved_chunk_as_dict(self):
        """Verify RetrievedChunk converts to serializable dict with source info."""
        chunk = RetrievedChunk(content="def hello(): pass", file_path="main.py", chunk_index=0, score=5)
        d = chunk.as_dict()
        self.assertEqual(d["content"], "def hello(): pass")
        self.assertEqual(d["source"]["file_path"], "main.py")
        self.assertEqual(d["score"], 5)

    def test_retrieve_lexical_scoring_and_secret_exclusion(self):
        """Verify query terms match content and secret files (.env) are never read."""
        (self.repo_dir / "auth.py").write_text("def authenticate_user(): pass", encoding="utf-8")
        (self.repo_dir / ".env").write_text("SECRET_KEY=authenticate_password", encoding="utf-8")

        results = self.retriever.retrieve(str(self.repo_dir), "authenticate user")
        self.assertGreater(len(results), 0)
        self.assertEqual(results[0]["source"]["file_path"], "auth.py")
        self.assertFalse(any(".env" in r["source"]["file_path"] for r in results))


if __name__ == "__main__":
    unittest.main()

