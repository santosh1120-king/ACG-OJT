"""Deterministic repository inspection used before an implementation task is selected."""
# Import os.walk for fast, prunable directory traversal.
import os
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
        
        # Collect safe, non-binary, moderately sized files (up to 200 files, under 250KB each),
        # pruning ignored folders so huge dependency trees are never walked.
        files: list[str] = []
        for current, dirnames, filenames in os.walk(root):
            dirnames[:] = [name for name in dirnames if name not in ignored]
            for filename in filenames:
                path = Path(current) / filename
                try:
                    if path.stat().st_size < 250_000:
                        files.append(str(path.relative_to(root)))
                except OSError:
                    continue
                if len(files) >= 200:
                    break
            if len(files) >= 200:
                break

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
