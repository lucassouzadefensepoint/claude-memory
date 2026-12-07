import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "skills" / "dream"))
import apply  # noqa: E402
import memory_mirror as mirror  # noqa: E402


class MirrorTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.src = Path(self.tmp.name) / "src"
        self.dest = Path(self.tmp.name) / "dest"
        self.src.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_keeps_long_memory_links_and_scrubs_secrets(self):
        slug = "feedback_always_run_the_integration_suite_before_merge"
        (self.src / f"{slug}.md").write_text("x", encoding="utf-8")
        (self.src / "MEMORY.md").write_text(f"- [rule]({slug}.md) see [[{slug}]]\npassword=hunter2\n", encoding="utf-8")
        mirror.mirror(self.src, self.dest)
        text = (self.dest / "MEMORY.md").read_text(encoding="utf-8")
        self.assertIn(f"({slug}.md)", text)
        self.assertIn(f"[[{slug}]]", text)
        self.assertNotIn("hunter2", text)

    def test_removes_deleted_memories(self):
        (self.src / "a.md").write_text("a", encoding="utf-8")
        mirror.mirror(self.src, self.dest)
        (self.src / "a.md").unlink()
        mirror.mirror(self.src, self.dest)
        self.assertFalse((self.dest / "a.md").exists())


class DreamMergeTest(unittest.TestCase):
    def test_keeps_local_secret_outside_the_change(self):
        base = ["token: [redacted]\n", "old rule\n"]
        local = ["token: real-value\n", "old rule\n"]
        proposal = ["token: [redacted]\n", "new rule\n"]
        self.assertEqual(apply.merge(base, proposal, local), ["token: real-value\n", "new rule\n"])

    def test_skips_change_on_redacted_line(self):
        with self.assertRaises(apply.Skip):
            apply.merge(["token: [redacted]\n"], ["token: other\n"], ["token: real\n"])

    def test_parses_english_and_portuguese_items(self):
        changes = ["## D-01 · change · [ ]\n", "- Files: a.md, b.md\n", "## D-02 · alterar · [x]\n", "- Arquivos: c.md\n"]
        items = apply.parse_items(changes)
        self.assertEqual(items["D-01"]["files"], ["a.md", "b.md"])
        self.assertEqual(items["D-02"]["files"], ["c.md"])
        self.assertEqual(items["D-02"]["status"], "x")


if __name__ == "__main__":
    unittest.main()
