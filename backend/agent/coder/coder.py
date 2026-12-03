# Import Python's JSON tool so text returned by the model can become Python data.
import json
# Import Path, a safer and clearer way to work with folders and files.
from pathlib import Path
# Import application settings, including provider keys and selected model names.
from config import settings
from agent.llm import groq_json
from agent.coder.file_diff import build_patch
# Import the data shape that describes one planned coding task.
from models.agent import TaskPlanItem
# Import the retriever whose safe-file rules keep secrets and vendor folders out of model prompts.
from agent.rag.retrieval import ProjectRetriever

# Limits that keep a prompt small enough to be fast and affordable.
MAX_CONTEXT_FILES = 12
MAX_FILE_CHARS = 20_000
MAX_PATCH_CHARS = 200_000

SYSTEM_PROMPT = (
    "You are a surgical coding agent. Return JSON with summary, modified_files and patch. "
    "patch must be a unified git diff only (paths relative to the repository root, usable with `git apply`); "
    "modify only files needed for the task."
)

# Groq models tend to emit their own patch dialect, so they return whole files and the app builds the diff.
FILES_PROMPT = (
    "You are a surgical coding agent. Return a JSON object: "
    '{"summary": "...", "files": [{"path": "relative/path", "content": "the COMPLETE new file text"}]}. '
    "Include only files you change or create. Keep all existing code that the task does not ask you to change. "
    "Only modify existing files whose full contents appear below."
)


class CoderAgent:
    """Ask the model to prepare a reviewable Git patch for one task."""

    def __init__(self):
        self.retriever = ProjectRetriever()

    # Collect the project files most relevant to the task, never including secrets or vendor folders.
    def _context(self, repository_path: str, query: str = "", budget: int | None = None) -> str:
        # Convert the text folder location into a Path object with useful file-search methods.
        root = Path(repository_path)
        safe_files = list(self.retriever._safe_files(root))
        by_relative = {str(path.relative_to(root)): path for path in safe_files}

        chosen: list[str] = []
        if query:
            # Put files whose excerpts best match the task first so the model sees the code it must edit.
            for chunk in self.retriever.retrieve(repository_path, query, limit=20):
                relative = chunk["source"]["file_path"]
                if relative in by_relative and relative not in chosen:
                    chosen.append(relative)
        for relative in sorted(by_relative):
            if relative not in chosen:
                chosen.append(relative)
        chosen = chosen[:MAX_CONTEXT_FILES]

        # Read each chosen file and join them into one labelled text block for the model request.
        # `errors='ignore'` prevents an unusual file encoding from stopping the whole agent run.
        listing = "\n".join(sorted(by_relative)[:200 if budget is None else 60])
        blocks: list[str] = []
        used = 0
        for relative in chosen:
            block = f"--- {relative} ---\n{by_relative[relative].read_text(errors='ignore')[:MAX_FILE_CHARS]}"
            # With a budget, include whole files only (a half file would produce a patch that cannot apply).
            if budget is not None and used + len(block) > budget:
                continue
            blocks.append(block)
            used += len(block)
        contents = "\n\n".join(blocks)
        return f"Files in repository:\n{listing}\n\n{contents}" if listing else contents

    def _prompt(self, task: TaskPlanItem, repository_path: str, feedback: str, budget: int | None = None) -> str:
        """Build the user message, adding the previous failure output when this is a retry."""
        query = f"{task.title}\n{task.description}"
        text = f"Task: {task.model_dump_json()}\nRepository context:\n{self._context(repository_path, query, budget)}"
        if feedback:
            text += (
                "\n\nYour previous attempt failed validation and was reverted. Study the failure output and "
                f"return a corrected patch against the ORIGINAL files:\n{feedback[:6000 if budget is None else 2500]}"
            )
        return text

    def _files_result(self, task: TaskPlanItem, repository_path: str, prompt: str, raw: str) -> dict:
        """Convert a whole-file answer into the same result shape, with a diff built by the app."""
        try:
            result = json.loads(raw or "{}")
            files = result.get("files", [])
        except (ValueError, AttributeError) as error:
            raise ValueError("The coder model returned a response that was not valid JSON.") from error
        if not isinstance(files, list):
            raise ValueError("The coder model returned an unexpected file list.")
        # A file counts as seen only when its contents were included in the prompt in full.
        root = Path(repository_path)
        visible = set()
        for path in self.retriever._safe_files(root):
            relative = path.relative_to(root).as_posix()
            block = f"--- {path.relative_to(root)} ---\n{path.read_text(errors='ignore')}"
            if block in prompt:
                visible.add(relative)
        patch, changed = build_patch(repository_path, files, visible)
        if len(patch) > MAX_PATCH_CHARS:
            raise ValueError("The coder model returned an unusable or oversized patch.")
        return {"task_id": task.task_id, "summary": result.get("summary") or "Patch prepared.",
                "modified_files": changed, "patch": patch}

    @staticmethod
    def _result(task: TaskPlanItem, raw: str) -> dict:
        """Parse the model's JSON answer into the dictionary the orchestrator expects."""
        try:
            result = json.loads(raw or "{}")
        except ValueError as error:
            raise ValueError("The coder model returned a response that was not valid JSON.") from error
        patch = result.get("patch", "") or ""
        if not isinstance(patch, str) or len(patch) > MAX_PATCH_CHARS:
            raise ValueError("The coder model returned an unusable or oversized patch.")
        files = result.get("modified_files", [])
        return {
            "task_id": task.task_id,
            "summary": result.get("summary", "Patch prepared."),
            "modified_files": [str(item) for item in files] if isinstance(files, list) else [],
            "patch": patch,
        }

    # Prepare a proposed code change for one task without directly changing the user's files.
    async def prepare(self, task: TaskPlanItem, repository_path: str, feedback: str = "") -> dict:
        if settings.groq_api_key:
            prompt = self._prompt(task, repository_path, feedback, budget=settings.groq_context_chars)
            return self._files_result(task, repository_path, prompt, await groq_json(FILES_PROMPT, prompt))

        if settings.gemini_api_key:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=settings.gemini_api_key)
            response = await client.aio.models.generate_content(
                model=settings.gemini_model,
                contents=f"{SYSTEM_PROMPT}\n\n{self._prompt(task, repository_path, feedback)}",
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            return self._result(task, response.text or "{}")

        # Stop safely when no provider key has been configured for this backend.
        if not settings.openai_api_key:
            # Return the same data shape as a normal result, but with an empty patch.
            return {
                "task_id": task.task_id,
                "summary": "No Gemini or OpenAI API key is configured (and no Groq key); no implementation patch was generated.",
                "modified_files": [],
                "patch": "",
                "provider_missing": True,
            }

        # Import the asynchronous OpenAI client only when the application is configured to use it.
        from openai import AsyncOpenAI

        # Create a client that authenticates requests using the configured secret key.
        client = AsyncOpenAI(api_key=settings.openai_api_key)
        # Ask the selected model to return a structured JSON response instead of normal chat text.
        response = await client.chat.completions.create(
            model=settings.openai_model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": self._prompt(task, repository_path, feedback)},
            ],
        )
        return self._result(task, response.choices[0].message.content or "{}")
