import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import journal as j  # noqa: E402

PROJECT = str(Path(tempfile.gettempdir()) / "my-project")


def rec(kind, content, **extra):
    return {"type": kind, "message": {"content": content}, "timestamp": "2026-11-16T12:00:00Z",
            "cwd": PROJECT, **extra}


class JournalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        j.configure(root / "repo", [PROJECT])
        self.transcript = root / "t.jsonl"
        self.transcript.write_text("", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def append(self, *records, partial=None):
        with self.transcript.open("a", encoding="utf-8") as fh:
            for r in records:
                fh.write(json.dumps(r) + "\n")
            if partial:
                fh.write(partial)

    def log(self):
        files = list(j.RAW.glob("*.md"))
        return files[0].read_text(encoding="utf-8") if files else ""

    def test_keeps_prompts_and_replies_drops_tools_and_thinking(self):
        self.append(
            rec("user", "check ticket 773"),
            rec("assistant", [{"type": "thinking", "thinking": "hidden plan"}]),
            rec("assistant", [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}}]),
            rec("user", [{"type": "tool_result", "tool_use_id": "t1", "content": "file listing"}]),
            rec("assistant", [{"type": "text", "text": "Alice tagged you."}]),
        )
        self.assertEqual(j.capture("abcdef123456", self.transcript), 2)
        log = self.log()
        self.assertIn("check ticket 773", log)
        self.assertIn("Alice tagged you.", log)
        for dropped in ("hidden plan", "file listing", '"command"'):
            self.assertNotIn(dropped, log)

    def test_keeps_ask_user_question_answers(self):
        self.append(
            rec("assistant", [{"type": "tool_use", "id": "q1", "name": "AskUserQuestion", "input": {}}]),
            rec("user", [{"type": "tool_result", "tool_use_id": "q1", "content": "Folder = D:\\notes"}]),
        )
        j.capture("abcdef123456", self.transcript)
        self.assertIn("User (answer)", self.log())
        self.assertIn("Folder = D:\\notes", self.log())

    def test_skips_meta_sidechain_and_system_text(self):
        self.append(
            rec("user", "<system-reminder>noise"),
            rec("user", "<task-notification>done</task-notification>"),
            rec("user", "subagent prompt", isSidechain=True),
            rec("user", "summary of earlier", isCompactSummary=True),
            rec("user", "real prompt"),
        )
        self.assertEqual(j.capture("abcdef123456", self.transcript), 1)

    def test_idempotent_and_waits_for_complete_lines(self):
        self.append(rec("user", "first"), partial='{"type": "user", "mess')
        j.capture("abcdef123456", self.transcript)
        j.capture("abcdef123456", self.transcript)
        self.assertEqual(self.log().count("first"), 1)
        with self.transcript.open("a", encoding="utf-8") as fh:
            fh.write('age": {"content": "second"}}\n')
        j.capture("abcdef123456", self.transcript)
        log = self.log()
        self.assertEqual(log.count("first"), 1)
        self.assertEqual(log.count("second"), 1)

    def test_scrubs_secrets(self):
        sample = "PGPASSWORD='FakePass#123' psql; Authorization: Bearer fakefakefakefake0000; api_key=fakekey99"
        text = j.scrub(sample)
        for leaked in ("FakePass#123", "fakefakefakefake0000", "fakekey99"):
            self.assertNotIn(leaked, text)

    def test_scrubs_password_typed_in_prose(self):
        self.assertNotIn("Fakepw@2099", j.scrub("the password is generic, not secret... Fakepw@2099!"))
        self.assertNotIn("Q4x", j.scrub("senha: Q4xpassword"))
        for kept in ("someone@example.com", "Story 11.1 → v1.1.1.sql", "TICKET-773 @Alice"):
            self.assertEqual(j.scrub(kept), kept)

    def test_scrub_keeps_paths_shas_and_file_names(self):
        path = "lib/features/ehr_data/appointment/presentation/pages/appointment_detail_page.dart:646"
        sha = "c8072dcfe" + "0" * 31
        story = "15-4-athena-embedded-panel-billed-codes-parity-v2.md"
        for kept in (path, sha, story):
            self.assertEqual(j.scrub(kept), kept)
        self.assertIn("[redacted]", j.scrub("token " + "aB3" * 15))

    def test_scrub_keeps_slugs_and_branch_names(self):
        for kept in (
            "name: feedback-user-owned-action-wait-and-remind-2026-11-13",
            "branch feature/proj-661-measures-activity-rules-expansion",
            "revision processfdbscreenrequest-00015-hol-with-a-long-suffix",
            "counter screening_failed_programs_per_run_2026_count",
        ):
            self.assertEqual(j.scrub(kept), kept)
        uuid = "c8072dcf-e29b-41d4-a716-446655440000"
        for leaked in (
            "AbC1-dEf2gHi3jKl4mNo5pQr6_sTu7vWx8yZa9bC",
            "x1-" + "k3j9q0z7w2m5n8b4v6c1x7z2" * 2,
            uuid + "-" + uuid,
            "ABCD1-EFGH2-IJKL3-MNOP4-QRST5-UVWX6-YZ789",
            "a1b2-c3d4-e5f6-g7h8-i9j0-k1l2-m3n4-o5p6-q7r8",
            "token-" + "aB3" * 15,
        ):
            self.assertNotIn(leaked, j.scrub("value " + leaked))

    def test_file_named_by_session_start_date(self):
        first = rec("user", "old prompt")
        first["timestamp"] = "2026-11-13T15:00:00Z"
        self.append(first)
        j.capture("abcdef123456", self.transcript)
        self.assertTrue((j.RAW / "2026-11-13-abcdef12.md").exists())

    def test_skips_headless_runs(self):
        self.append(rec("user", "scheduled wake", entrypoint="sdk-cli"))
        self.assertFalse(j.wanted(self.transcript))
        self.transcript.write_text("", encoding="utf-8")
        self.append(rec("user", "real prompt", entrypoint="cli"))
        self.assertTrue(j.wanted(self.transcript))

    def test_project_scope(self):
        self.assertTrue(j.is_tracked(PROJECT))
        self.assertTrue(j.is_tracked(os.path.join(PROJECT, ".claude", "worktrees", "feature-1")))
        self.assertFalse(j.is_tracked(PROJECT + "-other"))
        self.assertFalse(j.is_tracked(None))
        j.configure(j.REPO, [])
        self.assertTrue(j.is_tracked(PROJECT + "-other"))

    def test_no_config_does_nothing(self):
        j.CONFIG = Path(self.tmp.name) / "missing.json"
        self.assertFalse(j.load_config())


if __name__ == "__main__":
    unittest.main()
