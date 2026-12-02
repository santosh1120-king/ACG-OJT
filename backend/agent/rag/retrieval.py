"""Code-aware local retrieval with explicit secret and generated-file exclusions.

The service intentionally returns source metadata so agents can cite why a file was supplied.
Persistent pgvector storage is added through the Supabase migration; this implementation remains
usable before those credentials are configured by searching the current project safely.
"""
# Import dataclass for structured representation of retrieved code chunks.
from dataclasses import dataclass
# Import os.walk for fast, prunable directory traversal.
import os
# Import Path for filesystem traversal and file reads.
from pathlib import Path
# Import re for regex-based lexical search term extraction.
import re
# Import application settings for chunk size and max retrieval limits.
from config import settings

# Directories that must never be read or indexed.
EXCLUDED_DIRS = {".git", "node_modules", "dist", "build", ".venv", "venv", "__pycache__", ".next",
                 ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".idea", "coverage", ".cache"}
# Sensitive files containing secrets or private keys that must be omitted from retrieval context.
SECRET_NAMES = {".env", ".env.local", ".env.production", "credentials.json", "id_rsa"}
# File extensions containing readable text/code suitable for context ingestion.
TEXT_SUFFIXES = {".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".md", ".txt", ".yml", ".yaml", ".css", ".html", ".sql"}


@dataclass
class RetrievedChunk:
    """A segment of text extracted from a project file, scored by keyword relevance."""
    content: str       # The text excerpt
    file_path: str     # Relative file path inside the repository
    chunk_index: int   # Index of the chunk within the file
    score: int         # Match score based on query keyword frequency

    def as_dict(self) -> dict:
        """Format the chunk into a JSON-serializable dictionary with source attribution."""
        return {
            "content": self.content,
            "source": {"file_path": self.file_path, "chunk_index": self.chunk_index},
            "score": self.score,
        }


class ProjectRetriever:
    """Retrieve relevant, non-secret source excerpts by lexical relevance and path metadata."""

    def _safe_files(self, root: Path):
        """Yield project files that are safe to read, excluding secrets, vendor folders, and huge files."""
        # os.walk lets us prune excluded folders instead of descending into them (node_modules can hold millions of files).
        for current, dirnames, filenames in os.walk(root):
            dirnames[:] = [name for name in dirnames if name not in EXCLUDED_DIRS]
            for filename in filenames:
                path = Path(current) / filename
                # Skip sensitive files, binary/unsupported suffixes, and files larger than 250KB.
                if filename.lower() in SECRET_NAMES or path.suffix.lower() not in TEXT_SUFFIXES:
                    continue
                try:
                    if path.stat().st_size > 250_000:
                        continue
                except OSError:
                    continue
                yield path

    def retrieve(self, repository_path: str, query: str, limit: int | None = None) -> list[dict]:
        """Search the repository for excerpts matching search terms in the user query."""
        root = Path(repository_path)
        # Extract word tokens with 3 or more alphanumeric characters from the query.
        terms = set(re.findall(r"[a-zA-Z_][a-zA-Z0-9_]{2,}", query.lower()))
        results: list[RetrievedChunk] = []
        chunk_size = settings.rag_chunk_size
        step_size = max(1, chunk_size - settings.rag_chunk_overlap)

        # Iterate through safe project files and create overlapping sliding-window chunks.
        for path in self._safe_files(root):
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue

            for index, start in enumerate(range(0, len(text), step_size)):
                content = text[start:start + chunk_size]
                lowered = content.lower()
                # Compute lexical score by counting occurrences of each query term.
                score = sum(lowered.count(term) for term in terms)
                if score > 0:
                    results.append(RetrievedChunk(content, str(path.relative_to(root)), index, score))

        # Sort candidate chunks in descending order of relevance score.
        results.sort(key=lambda item: item.score, reverse=True)
        # Return the top N chunks as dictionaries.
        max_results = limit or settings.rag_max_results
        return [item.as_dict() for item in results[:max_results]]
