"""Test the native probe without launching an agent."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import compact_probe


class Terminal:
    def __init__(self, client, completion=True, recall=True):
        self.prompt = "›" if client == "codex" else ">"
        self.compaction_marker = {
            "codex": "• Context compacted · 6s",
            "gemini": "──── Conversation compacted ────",
        }[client]
        self.completion = completion
        self.recall = recall
        self.output = ""
        self.editor = ""
        self.commands = []
        self.submissions = []

    def __call__(self, *args):
        self.commands.append(args)
        if args[0] == "capture-pane":
            return f"{self.output}\n{self.prompt} {self.editor}\n? for shortcuts\n"
        if args[:3] == ("send-keys", "-l", "--"):
            self.editor = args[3]
        if args == ("send-keys", "Enter"):
            self.submissions.append(self.editor)
            if len(self.submissions) == 1:
                self.output = "Hello operator\nREADY-aaaabbbb"
            elif self.editor == "/compact" and self.completion:
                self.output = self.compaction_marker
            elif len(self.submissions) == 3 and self.recall:
                self.output += "\nHello operator\naaaabbbb NO-RETRY-cccc"
            self.editor = ""
        return ""


class CompactProbeTests(unittest.TestCase):
    def run_probe(self, client, terminal):
        with (
            tempfile.TemporaryDirectory() as cwd,
            patch.object(compact_probe.shutil, "which", side_effect=lambda name: name),
            patch.object(
                compact_probe, "_tmux", side_effect=lambda _, __, *args: terminal(*args)
            ),
            patch.object(
                compact_probe.secrets,
                "token_hex",
                side_effect=["socket", "aaaa", "bbbb", "cccc"],
            ),
            patch.object(compact_probe.time, "sleep"),
            patch.object(
                compact_probe.time, "monotonic", side_effect=range(0, 100_000, 5)
            ),
        ):
            return compact_probe.probe(
                client, compact_probe.CLIENTS[client][1], "medium", Path(cwd)
            )

    def test_both_native_markers_and_recall(self):
        for client in compact_probe.CLIENTS:
            with self.subTest(client=client):
                terminal = Terminal(client)
                status, detail = self.run_probe(client, terminal)
                self.assertEqual(status, "pass")
                self.assertEqual(terminal.submissions[1], "/compact")
                self.assertEqual(terminal.commands[-1], ("kill-server",))
                self.assertNotIn("aaaabbbb", detail)
                if client == "codex":
                    self.assertEqual(
                        terminal.commands[0][-4:],
                        ("--sandbox", "read-only", "--ask-for-approval", "never"),
                    )
                else:
                    self.assertEqual(
                        terminal.commands[0][-4:],
                        ("--model", "gemini-4-neon-medium", "--mode", "plan"),
                    )

    def test_workspace_prompt_never_receives_enter(self):
        terminal = Terminal("codex")
        terminal.output = "Do you trust this workspace?"
        self.assertEqual(self.run_probe("codex", terminal)[0], "approval")
        self.assertFalse(terminal.submissions)
        self.assertEqual(terminal.commands[-1], ("kill-server",))

    def test_gemini_first_prompt_with_trailing_blank_rows(self):
        screen = (
            "> Plan mode: research & plan only (shift+tab to cycle)\n? for shortcuts"
            + "\n" * 40
        )
        self.assertTrue(compact_probe._ready("gemini", screen))

    def test_requires_native_completion(self):
        terminal = Terminal("gemini", completion=False)
        self.assertEqual(self.run_probe("gemini", terminal)[0], "unverified")
        self.assertEqual(len(terminal.submissions), 2)

    def test_requires_recall_with_prohibition(self):
        terminal = Terminal("codex", recall=False)
        self.assertEqual(self.run_probe("codex", terminal)[0], "unverified")
        self.assertEqual(len(terminal.submissions), 3)

    def test_terminal_error_cleans_up_private_server(self):
        terminal = Terminal("codex")

        def disconnected(*args):
            if args[0] == "capture-pane":
                raise subprocess.CalledProcessError(1, args, stderr="private details")
            return terminal(*args)

        status, detail = self.run_probe("codex", disconnected)
        self.assertEqual(status, "unverified")
        self.assertNotIn("private details", detail)
        self.assertEqual(terminal.commands[-1], ("kill-server",))


if __name__ == "__main__":
    unittest.main()
