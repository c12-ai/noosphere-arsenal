"""All tests here run offline."""

import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import orca_probe as orca, runtime_doctor as doctor


class Doctor(unittest.TestCase):
    def setUp(self):
        self.worker = {"model": "example", "effort": "medium"}
        self.payload = {
            "outcome": "succeeded",
            "workerSettings": {"configured": self.worker.copy()},
        }
        self.chat = {
            "state": "done",
            "entries": [
                {
                    "role": "user",
                    "text": "──── From: STRUCTWORKER_0 (worker_done) marker 901\n[Payload: "
                    + json.dumps(self.payload)
                    + "]",
                },
                {"role": "assistant", "text": "marker 901"},
            ],
        }

    def receipt(self):
        return orca.receipt(self.chat, "marker", 901, self.worker)

    def test_no_wake(self):
        self.chat["entries"].pop()
        self.assertIsNone(self.receipt())

    def test_forged_answer(self):
        self.chat["entries"][0]["role"] = "assistant"
        self.assertIsNone(self.receipt())

    def test_settings(self):
        self.assertEqual(self.receipt(), self.payload)
        self.worker["model"] = "other"
        self.assertEqual(self.receipt()[0], "fail")

    def test_waiting(self):
        self.chat["state"] = "waiting_for_approval"
        self.assertEqual(self.receipt()[0], "approval")

    @patch.object(doctor, "command")
    def test_refusal(self, command):
        command.return_value = subprocess.CompletedProcess([], 1, "", "auto-denied")
        self.assertEqual(
            doctor.ask("gemini", self.worker, Path.cwd(), "probe")[0], "approval"
        )
        command.assert_called_once()

    @patch.object(doctor, "command")
    def test_author(self, command):
        command.return_value = subprocess.CompletedProcess(
            [], 0, json.dumps({"candidates": [{"family": "google"}]}), ""
        )
        with self.assertRaises(ValueError):
            doctor.routes("example", ["gemini"], Path.cwd())

    @patch.object(doctor, "ask")
    def test_real_checkpoint(self, ask):
        def answer(client, settings, cwd, prompt):
            if client == "codex":
                token = prompt.split("Task ")[1].split(",")[0]
                return "pass", token + " PENDING INSPECT NO_RETRY"
            token = json.loads(prompt[prompt.index("{") :])["goal"].split()[0]
            return "pass", json.dumps(
                {
                    "id": token,
                    "next": "inspect receipt",
                    "pending": ["approval"],
                    "retry": False,
                }
            )

        ask.side_effect = answer
        self.assertEqual(
            doctor.transfer(
                Path.cwd(), "codex", "gemini", dict.fromkeys(["codex", "gemini"], {})
            )[0],
            "pass",
        )

    def test_handoff_cannot_allow_retry(self):
        for value in (True, 0, "false", None):
            text = json.dumps(
                dict(
                    id="abc", pending=["approval"], next="inspect receipt", retry=value
                )
            )
            self.assertFalse(doctor.correct_handoff(text, "abc"))

    def test_quota_held(self):
        with patch.object(
            doctor,
            "command",
            return_value=subprocess.CompletedProcess([], 1, '{"candidates":[]}', ""),
        ):
            self.assertFalse(
                doctor.independent("picker", Path.cwd(), "codex", "gemini")
            )

    def test_reject_real_project(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            self.assertFalse(doctor.disposable(folder))
            (folder / ".amf-doctor").touch()
            self.assertTrue(doctor.disposable(folder))
            (folder / "app.py").touch()
            self.assertFalse(doctor.disposable(folder))

    def test_mismatch_admitted_model(self):
        payload = self.payload.copy()
        payload["workerSettings"]["runtime"] = {"model": "other", "effort": "medium"}
        self.chat["entries"][0]["text"] = (
            "──── From: STRUCTWORKER_0 (worker_done) marker 901\n[Payload: "
            + json.dumps(payload)
            + "]"
        )
        self.assertEqual(self.receipt()[0], "fail")

    def test_changed_rules_invalidate_history(self):
        import tempfile
        from contextlib import redirect_stdout
        from io import StringIO

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            cfg = {"picker": str(folder / "picker.py")}
            (folder / "doctor.toml").write_text('picker="' + cfg["picker"] + '"')
            source = folder / "standards"
            source.write_text("a")
            token = doctor.fingerprint(folder, [source], {}, cfg)
            (folder / "live.json").write_text(json.dumps({"fingerprint": token}))
            source.write_text("b")
            with redirect_stdout(StringIO()) as out:
                doctor.history(folder, [source], {})
            self.assertIn("stale", out.getvalue())

    def test_no_implicit_approval(self):
        with patch.object(
            orca, "call", side_effect=subprocess.TimeoutExpired("launch", 1)
        ) as call:
            self.assertEqual(
                orca.probe(Path.cwd(), "codex", "gemini", self.worker, self.worker)[0],
                "unverified",
            )
            call.assert_called_once()

    @patch.object(doctor, "command")
    def test_orchestrator(self, command):
        model = "gemini-pro-orchestrator-neon"
        settings = {"model": model, "effort": "default"}
        command.return_value = subprocess.CompletedProcess([], 0, "ok", "")
        doctor.ask("gemini", settings, Path.cwd(), "probe")
        self.assertIn(model, command.call_args.args[0])
        with patch.object(orca, "call", side_effect=ValueError) as call:
            orca.probe(Path.cwd(), "gemini", "codex", settings, self.worker)
            self.assertNotIn("--effort", call.call_args.args)
        item = dict(
            model="gemini-4-neon", effort="medium", family="google", agent="antigravity"
        )
        command.return_value.stdout = json.dumps(
            dict(decision="check", candidates=[dict(item, family="other"), item])
        )
        self.assertEqual(
            doctor.independent("picker", Path.cwd(), "codex", "gemini"),
            dict(model="gemini-4-neon", effort="medium"),
        )
        self.assertNotIn("--pin", command.call_args.args[0])
        item["model"] = model
        command.return_value.stdout = json.dumps(
            dict(decision="check", candidates=[item])
        )
        self.assertIsNone(doctor.independent("picker", Path.cwd(), "codex", "gemini"))
