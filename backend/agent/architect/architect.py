"""Deterministic repository inspection used before an implementation task is selected."""
# Import Path for reading directory structures safely.
from pathlib import Path


class ArchitectAgent:
    """Describe existing project boundaries and tech stack without modifying the repository."""

    async def inspect(self, repository_path: str) -> dict:
        """Scan project files to summarize architecture, technologies, and directory layout."""
        # Convert path to a Path object.
        root = Path(repository_path)
        # Folders that should never be scanned for architectural understanding.
        ignored = {".git", "node_modules", "dist", "build", ".venv", "venv", "__pycache__"}
        
        # Collect safe, non-binary, moderately sized files (up to 200 files, under 250KB each).
        files = [
            str(path.relative_to(root))
            for path in root.rglob("*")
            if path.is_file() and not ignored.intersection(path.parts) and path.stat().st_size < 250_000
        ][:200]

        # Detect the presence of key technology stacks based on file paths and extensions.
        markers = {
            "frontend": any(Path(path).parts and Path(path).parts[0] in {"frontend", "src"} for path in files),
            "python": any(path.endswith(".py") for path in files),
            "javascript": any(path.endswith((".js", ".jsx", ".ts", ".tsx")) for path in files),
            "docker": any(Path(path).name.lower().startswith("dockerfile") for path in files),
        }

        # Return a structured summary dictionary for the orchestrator and planner.
        return {
            "repository_path": str(root),
            "files": files,
            "technologies": [name for name, present in markers.items() if present],
        }
