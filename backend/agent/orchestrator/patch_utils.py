"""Inspect and vet unified diffs produced by a language model before they touch a workspace."""
import re
from pathlib import PurePosixPath

# Files a generated patch may never create or modify.
PROTECTED_NAMES = {".env", ".env.local", ".env.production", "credentials.json", "id_rsa"}

_DIFF_HEADER = re.compile(r"^diff --git a/(?P<a>.+?) b/(?P<b>.+)$")


def parse_patch(patch: str) -> list[dict]:
    """List the files a unified diff changes as dicts with `path` and `change` (created, modified, deleted)."""
    files: list[dict] = []
    current: dict | None = None
    for line in patch.splitlines():
        header = _DIFF_HEADER.match(line)
        if header:
            current = {"path": header.group("b"), "change": "modified"}
            files.append(current)
        elif current is not None and line.startswith("new file mode"):
            current["change"] = "created"
        elif current is not None and line.startswith("deleted file mode"):
            current["change"] = "deleted"
        elif current is None and line.startswith("+++ ") and not line.startswith("+++ /dev/null"):
            # Plain `---`/`+++` diffs without a `diff --git` header.
            path = line[4:].strip()
            path = path[2:] if path.startswith(("a/", "b/")) else path
            files.append({"path": path, "change": "modified"})
    return files


def validate_patch(patch: str) -> str | None:
    """Return a reason the patch must be refused, or None when every path stays inside the repository."""
    if not patch.strip():
        return "The patch is empty."
    files = parse_patch(patch)
    if not files:
        return "The patch does not contain any file changes."
    for item in files:
        raw = item["path"].strip().strip('"')
        path = PurePosixPath(raw.replace("\\", "/"))
        if path.is_absolute() or re.match(r"^[A-Za-z]:", raw):
            return f"Patch path must be relative: {raw}"
        if ".." in path.parts:
            return f"Patch path escapes the repository: {raw}"
        if ".git" in path.parts:
            return f"Patch may not modify git internals: {raw}"
        if path.name.lower() in PROTECTED_NAMES:
            return f"Patch may not modify protected file: {raw}"
    return None
