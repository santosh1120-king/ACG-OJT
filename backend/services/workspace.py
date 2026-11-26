"""Safe, project-scoped workspace access used by agent tools and API routes."""
# Import Path for cross-platform, secure path operations.
from pathlib import Path
# Import HTTPException to return standard HTTP error codes when an invalid path is submitted.
from fastapi import HTTPException
# Import application settings containing the allowed agent workspace root directory.
from config import settings


class WorkspaceService:
    """Resolve paths safely without permitting an agent or browser to escape its workspace root."""

    def resolve_repository(self, requested_path: str) -> Path:
        """Validate that a requested repository path lies strictly inside the allowed workspace root."""
        # The configured base folder containing all projects.
        root = settings.workspace_root_path()
        # Expand user directory (e.g. ~) and resolve symlinks/relative segments (..).
        candidate = Path(requested_path).expanduser().resolve()
        try:
            # relative_to raises ValueError if candidate is not a subpath of root (prevents directory traversal).
            candidate.relative_to(root)
        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail="Repository path is outside the configured agent workspace."
            ) from error
        # Ensure the candidate actually exists on disk and is a directory.
        if not candidate.is_dir():
            raise HTTPException(
                status_code=422,
                detail="Repository workspace does not exist or is not a directory."
            )
        return candidate

    def resolve_file(self, repository: Path, relative_path: str) -> Path:
        """Validate that a target file path remains within the specified project repository directory."""
        # Combine the repository path and the relative path, then resolve absolute path.
        candidate = (repository / relative_path).resolve()
        try:
            # Check containment within the specific repository folder.
            candidate.relative_to(repository)
        except ValueError as error:
            raise HTTPException(
                status_code=422,
                detail="File path escapes the project workspace."
            ) from error
        return candidate


# Export a singleton instance for use across routes and agents.
workspace_service = WorkspaceService()
