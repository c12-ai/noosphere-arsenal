"""All tests here run offline."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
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

    def test_bundled_policy_inputs_invalidate_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp).resolve()
            policy = home / "bundle/policy"
            policy.mkdir(parents=True)
            base = home / ".config/noosphere-arsenal"
            base.mkdir(parents=True)
            (base / "doctor.toml").write_text('clients = ["codex"]\n')
            with (
                patch.object(doctor, "POLICY_DIR", policy),
                patch.object(Path, "home", return_value=home),
                patch.object(doctor.shutil, "which", return_value=None),
            ):
                for path in (
                    policy / "doctor_picker.py",
                    policy / "pick.py",
                    policy / "defaults.json",
                    base / "policy.json",
                ):
                    with self.subTest(path=path):
                        token = doctor.fingerprint(base, [], {}, {})
                        (base / "live.json").write_text(
                            json.dumps({"fingerprint": token})
                        )
                        path.write_text("changed")
                        with redirect_stdout(StringIO()) as out:
                            doctor.history(base, [], {})
                        self.assertIn("stale", out.getvalue())

    def test_live_probes_use_bundled_or_custom_configuration(self):
        for mode, checks, expected in (
            ("bundled", ("startup", "policy"), 0),
            ("bad_filename", ("startup", "policy"), 1),
            ("missing_global_marker", ("startup", "policy"), 1),
            ("custom_probe", ("startup", "skill"), 0),
            ("external_picker", ("startup", "skill"), 0),
        ):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp).resolve()
                bundle = folder / "policy"
                bundle.mkdir()
                picker = bundle / "doctor_picker.py"
                config = 'clients = ["codex"]\n'
                if mode in ("custom_probe", "external_picker"):
                    config += 'greeting = "Hello operator"\nskill = "custom-skill"\npurpose = "routing"\n'
                if mode == "external_picker":
                    picker = folder / "external.py"
                    config += f'picker = "{picker}"\n'
                picker.touch()
                settings = folder / "doctor.toml"
                settings.write_text(config)
                settings.chmod(0o600)

                def answer(client, route, cwd, prompt):
                    marker = (cwd / "AGENTS.md").read_text().split()[1]
                    if "custom-skill" in config:
                        self.assertIn("routing", prompt)
                        return doctor.PASS, f"Hello operator {marker} custom-skill"
                    self.assertNotIn("pick.py", prompt)
                    self.assertNotIn("AMF-POLICY-V1", prompt)
                    self.assertNotIn("greeting", prompt)
                    policy_marker = (
                        "" if mode == "missing_global_marker" else "AMF-POLICY-V1"
                    )
                    script = "custom-pick.py" if mode == "bad_filename" else "pick.py"
                    return doctor.PASS, f"{marker}\n{policy_marker}\n{script}"

                coord = dict(version="test", host="offline", quota_sources={})
                with (
                    patch.object(doctor, "POLICY_DIR", bundle),
                    patch.object(
                        doctor, "routes", return_value=(coord, {"codex": self.worker})
                    ) as routes,
                    patch.object(doctor, "ask", side_effect=answer),
                    patch.object(doctor.shutil, "which", return_value=None),
                    redirect_stdout(StringIO()),
                ):
                    self.assertEqual(
                        doctor.run(folder, ["codex"], {}, [], False), expected
                    )
                    self.assertEqual(routes.call_args.args[0], picker)
                report = json.loads((folder / "live.json").read_text())["checks"]
                self.assertEqual(
                    set(report), {"codex.routing", *(f"codex.{c}" for c in checks)}
                )
                self.assertEqual(
                    report["codex.startup"][0],
                    "fail" if mode == "missing_global_marker" else "pass",
                )
                self.assertEqual(
                    report[f"codex.{checks[1]}"][0],
                    "fail" if mode == "bad_filename" else "pass",
                )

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
