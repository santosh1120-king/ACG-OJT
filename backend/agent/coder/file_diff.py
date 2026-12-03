"""Build a `git apply`-able diff from whole file contents, so the model never has to hand-write one."""
import difflib
from pathlib import Path, PurePosixPath

NO_NEWLINE = "\\ No newline at end of file\n"


def _safe_relative(path: str) -> str:
    """Return a clean repository-relative path, or raise for anything that could leave the repository."""
    cleaned = path.strip().replace("\\", "/")
    pure = PurePosixPath(cleaned)
    if not cleaned or pure.is_absolute() or ".." in pure.parts or ":" in cleaned:
        raise ValueError(f"The coder model returned an unsafe file path: {path}")
    return pure.as_posix()


def build_patch(repository_path: str, files: list[dict], visible: set[str]) -> tuple[str, list[str]]:
    """Turn [{path, content}] into one unified diff.

    `visible` holds the files whose full text the model was shown. Rewriting an existing file it never saw
    would silently destroy code, so that is refused.
    """
    root = Path(repository_path).resolve()
    patch: list[str] = []
    changed: list[str] = []
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str) or not isinstance(item.get("content"), str):
            raise ValueError("The coder model returned a file entry without a path and content.")
        relative = _safe_relative(item["path"])
        target = (root / relative).resolve()
        if root not in target.parents:
            raise ValueError(f"The coder model returned a path outside the repository: {relative}")
        exists = target.is_file()
        if exists and relative not in visible:
            raise ValueError(f"The coder model tried to rewrite a file it was not shown: {relative}")

        old = target.read_bytes().decode("utf-8") if exists else ""
        new = item["content"].replace("\r\n", "\n")
        if new and not new.endswith("\n"):
            new += "\n"
        if "\r\n" in old:
            new = new.replace("\n", "\r\n")
        if new == old:
            continue

        body = difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                                    fromfile=f"a/{relative}" if exists else "/dev/null", tofile=f"b/{relative}")
        patch.append(f"diff --git a/{relative} b/{relative}\n" + ("" if exists else "new file mode 100644\n"))
        patch.extend(line if line.endswith("\n") else line + "\n" + NO_NEWLINE for line in body)
        changed.append(relative)
    return "".join(patch), changed
