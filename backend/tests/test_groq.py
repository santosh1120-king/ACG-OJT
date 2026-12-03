"""Groq is preferred when configured, and requests stay small."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from agent.coder.coder import CoderAgent
from agent.coder.file_diff import build_patch
from agent.planner.planner import PlannerAgent
from models.agent import TaskPlanItem
from services.redact import redact


class TestGroq(unittest.IsolatedAsyncioTestCase):
    async def test_planner_uses_groq_first(self):
        reply = json.dumps({"tasks": [{"task_id": "task-1", "title": "T", "description": "D"}]})
        with patch("config.settings.groq_api_key", "gsk_testkey123"), patch("config.settings.gemini_api_key", "other"), \
             patch("agent.planner.planner.groq_json", new=AsyncMock(return_value=reply)) as call:
            tasks, source = await PlannerAgent().plan_with_source("Add a feature please")
        self.assertEqual(source, "groq")
        self.assertEqual(len(tasks), 1)
        self.assertIn("Add a feature please", call.await_args.args[1])

    async def test_coder_sends_whole_files_within_the_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "small.py").write_text("SMALL = 1\n")
            Path(tmp, "huge.py").write_text("x = 1\n" * 3000)
            with patch("config.settings.groq_api_key", "gsk_testkey123"), patch("config.settings.groq_context_chars", 2000), \
                 patch("agent.coder.coder.groq_json", new=AsyncMock(return_value='{"files": [{"path": "small.py", "content": "SMALL = 2"}]}')) as call:
                result = await CoderAgent().prepare(TaskPlanItem(task_id="t", title="small", description="small"), tmp)
        prompt = call.await_args.args[1]
        self.assertIn("+SMALL = 2", result["patch"])
        self.assertIn("SMALL = 1", prompt)
        self.assertNotIn("--- huge.py ---", prompt)
        self.assertLess(len(prompt), 4000)

    def test_diff_built_from_whole_files_applies_with_git(self):
        for old in (b"a = 1\nb = 2\n", b"a = 1\r\nb = 2\r\n", b"a = 1\nb = 2"):
            with tempfile.TemporaryDirectory() as tmp:
                Path(tmp, "m.py").write_bytes(old)
                patch_text, changed = build_patch(tmp, [{"path": "m.py", "content": "a = 1\nb = 3\n"},
                                                        {"path": "pkg/new.py", "content": "c = 4\n"}], {"m.py"})
                done = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], input=patch_text.encode(), cwd=tmp, capture_output=True)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(changed, ["m.py", "pkg/new.py"])
                self.assertIn(b"b = 3", Path(tmp, "m.py").read_bytes())
                self.assertEqual(Path(tmp, "pkg", "new.py").read_bytes().strip(), b"c = 4")

    def test_unsafe_or_unseen_files_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "secret.py").write_text("keep me")
            for path, seen in (("../x.py", set()), ("/etc/passwd", set()), ("C:/x.py", set()), ("secret.py", set())):
                with self.assertRaises(ValueError, msg=path):
                    build_patch(tmp, [{"path": path, "content": "x"}], seen)

    def test_groq_key_is_redacted(self):
        with patch("config.settings.groq_api_key", "gsk_testkey123"):
            self.assertNotIn("gsk_testkey123", redact("bad key gsk_testkey123"))
