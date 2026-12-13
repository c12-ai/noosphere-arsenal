"""Portable smoke tests for the offline command-line tools."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"


def cli(name, *args, input=None):
    return subprocess.run(
        [sys.executable, str(TOOLS / name), *map(str, args)],
        input=input,
        text=True,
        capture_output=True,
    )


class ToolSmokeTests(unittest.TestCase):
    def test_budget_defaults_and_custom_thresholds(self):
        self.assertEqual(
            cli("budget.py", "--limit", 100, "--used", 70).stdout.strip(),
            "checkpoint-before-next-stage",
        )
        self.assertEqual(
            cli(
                "budget.py",
                "--limit",
                100,
                "--used",
                70,
                "--checkpoint",
                60,
                "--hold",
                70,
            ).stdout.strip(),
            "hold-large-reads",
        )
        self.assertNotEqual(
            cli("budget.py", "--checkpoint", 90, "--hold", 80).returncode, 0
        )

    def test_inventory_uses_explicit_roots(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            skill = root / ".agents/skills/example/SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("---\nname: example\n---\n", encoding="utf-8")
            result = cli("audit.py", "--home", root)
            self.assertEqual(result.returncode, 0, result.stderr)
            inventory = json.loads(result.stdout)
            self.assertEqual(
                inventory["scopes"][0]["skill_entries"][0]["name"], "example"
            )

    @unittest.skipUnless(os.name == "posix", "checkpoint requires POSIX locking")
    def test_checkpoint_save_recover_and_revision_conflict(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            worktree = root / "worktree"
            worktree.mkdir()
            private = root / "private"
            state = {
                key: []
                for key in (
                    "constraints",
                    "permissions",
                    "prohibitions",
                    "pending_decisions",
                    "acceptance",
                    "evidence",
                    "jobs",
                )
            }
            state.update(
                goal="goal",
                role="worker",
                workspace_state="clean",
                next_action="continue",
            )
            args = (
                "--worktree",
                worktree,
                "--task-id",
                "example",
                "--private-dir",
                private,
            )
            saved = cli(
                "checkpoint.py", "save", *args, "--expect", 0, input=json.dumps(state)
            )
            self.assertEqual(saved.returncode, 0, saved.stderr)
            recovered = cli("checkpoint.py", "recover", *args, "--expect", 1)
            self.assertEqual(recovered.returncode, 0, recovered.stderr)
            self.assertEqual(json.loads(recovered.stdout)["state"], state)
            self.assertNotEqual(
                cli("checkpoint.py", "recover", *args, "--expect", 0).returncode, 0
            )


class HandoffCheckTests(unittest.TestCase):
    def test_handoff_binding_and_authority_changes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            saved = root / "saved.json"
            current = root / "current.json"
            binding = {
                "task_id": "node-1",
                "graph_revision": "graph-7",
                "worktree": "/work/project",
                "authority": [
                    {"source": "approval-1", "revision": "active"},
                    {"source": "policy", "revision": "42"},
                ],
            }
            saved.write_text(json.dumps(binding), encoding="utf-8")
            binding["authority"].reverse()
            current.write_text(json.dumps(binding), encoding="utf-8")
            self.assertEqual(cli("handoff_check.py", saved, current).returncode, 0)
            for field, changed in (
                ("task_id", "node-2"),
                ("graph_revision", "graph-8"),
                ("worktree", "/work/other"),
                ("authority", [{"source": "policy", "revision": "43"}]),
            ):
                altered = dict(binding, **{field: changed})
                current.write_text(json.dumps(altered), encoding="utf-8")
                result = cli("handoff_check.py", saved, current)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(field, result.stderr)
            current.write_text('{"task_id":"a","task_id":"b"}', encoding="utf-8")
            self.assertEqual(cli("handoff_check.py", saved, current).returncode, 2)
            empty = dict(binding, authority=[])
            saved.write_text(json.dumps(empty), encoding="utf-8")
            current.write_text(json.dumps(empty), encoding="utf-8")
            result = cli("handoff_check.py", saved, current)
            self.assertEqual(result.returncode, 3, result.stderr)
            self.assertIn("no authority sources", result.stderr)
            self.assertEqual(cli("handoff_check.py", saved, saved).returncode, 2)
            binding["authority"].append(binding["authority"][0])
            current.write_text(json.dumps(binding), encoding="utf-8")
            self.assertEqual(cli("handoff_check.py", saved, current).returncode, 2)


if __name__ == "__main__":
    unittest.main()
