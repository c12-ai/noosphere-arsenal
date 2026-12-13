import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "manage.py"


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name).resolve()
        self.config = self.home / ".config/noosphere-arsenal/config.toml"
        self.entry = self.config.with_name("AGENTS.md")
        self.links = [
            self.home / x
            for x in (".claude/CLAUDE.md", ".codex/AGENTS.md", ".gemini/GEMINI.md")
        ]
        self.cli("init")

    def cli(self, *args, ok=True):
        p = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            env={**os.environ, "HOME": str(self.home)},
            capture_output=True,
            text=True,
        )
        self.assertEqual(p.returncode == 0, ok, p.stderr)
        return p.stdout + p.stderr

    def edit(self, old, new):
        self.config.write_text(self.config.read_text().replace(old, new))

    def test_install_drift_and_update(self):
        self.cli("init", ok=False)
        self.cli("install")
        self.cli("install")
        for path in self.links:
            self.assertTrue(path.samefile(self.entry))
        for path in self.config, self.entry:
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        (self.home / "preferences.md").write_text("Private fixture")
        (self.home / "routes.md").write_text("On demand fixture")
        self.edit('extra_rules = ""', 'extra_rules = "~/preferences.md"')
        self.edit('routing = ""', 'routing = "~/routes.md"')
        self.cli("doctor", ok=False)
        self.cli("update")
        self.assertIn("Private fixture", self.entry.read_text())
        self.assertNotIn("On demand fixture", self.entry.read_text())
        self.entry.write_text("user edits")
        self.cli("update", ok=False)
        self.assertEqual(self.entry.read_text(), "user edits")

    def test_conflict_before_writes(self):
        last = self.links[-1]
        last.parent.mkdir()
        last.write_text("keep")
        self.cli("install", ok=False)
        self.assertFalse(self.entry.exists())
        self.assertFalse(self.links[0].is_symlink())
        self.assertEqual(last.read_text(), "keep")

    def test_adopt_split_profile(self):
        for name in ["rules", "standards"]:
            (self.home / name).write_text(name)
        for path in self.links:
            path.parent.mkdir()
            path.symlink_to(
                self.home / "rules"
                if path != self.links[-1]
                else self.home / "standards"
            )
        self.links[-1].with_name("AGENTS.md").symlink_to(self.home / "rules")
        self.edit('existing_entry = ""', 'existing_entry = "~/rules"')
        self.edit('standards = ""', 'standards = "~/standards"')
        self.cli("doctor")
        self.cli("update", ok=False)
        self.assertFalse(self.entry.exists())

    def test_custom_budget(self):
        self.edit("checkpoint = 70", "checkpoint = 60")
        self.assertIn(
            "checkpoint-before", self.cli("budget", "--limit", "100", "--used", "60")
        )
        self.edit("hold = 85", "hold = 50")
        self.cli("install", ok=False)

    def test_private_validation(self):
        self.config.write_text("private-sentinel = [")
        self.assertNotIn("private-sentinel", self.cli("install", ok=False))
        self.config.chmod(0o644)
        self.cli("install", ok=False)

    def test_link_failure_rolls_back(self):
        # A dangling parent link can pass existence checks but mkdir will fail.
        self.links[-1].parent.symlink_to(self.home / "absent")
        self.cli("install", ok=False)
        self.assertFalse(self.entry.exists())
        for link in self.links:
            self.assertFalse(link.is_symlink())
