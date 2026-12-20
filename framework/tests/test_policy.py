"""Clean-room tests. The two temporary CLIs never access a real account."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MANAGE = ROOT / "manage.py"
PICK = ROOT / "policy/pick.py"
PROBE = PICK.with_name("doctor_picker.py")


class Policy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.base = self.home / ".config/noosphere-arsenal"
        self.env = {
            "HOME": str(self.home),
            "PATH": str(self.home),
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        for name in ("codex", "agy"):
            cli = self.home / name
            cli.write_text(
                f"#!{sys.executable}\n"
                + """import sys,json,os,re,pathlib
if "--version" in sys.argv:print("fixture")
elif "usage" in sys.argv:
    pct=int(os.getenv("PCT","80"))/100
    print(json.dumps({"command":{"data":{"groups":[{"buckets":[{"id":k,"remaining_fraction":pct} for k in ("gemini-5h","gemini-weekly")]}]}}}))
else:
    text=(pathlib.Path.home()/".config/noosphere-arsenal/AGENTS.md").read_text()
    assert "AMF-POLICY-V1" in text and "policy/pick.py" in text
    print(re.search("[0-9a-f]{16}",pathlib.Path("AGENTS.md").read_text())[0])
    print("AMF-POLICY-V1")
    print("pick.py")
"""
            )
            cli.chmod(0o700)
        self.cli(MANAGE, "init")
        self.config = self.base / "config.toml"
        self.config.write_text(self.config.read_text().replace('"claude-code", ', ""))
        self.cli(MANAGE, "install")

    def cli(self, path, *args, code=0):
        result = subprocess.run(
            [sys.executable, str(path), *args],
            cwd=self.home,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return result.stdout

    def pick(self, *args, code=0):
        return json.loads(self.cli(PICK, *args, code=code))

    def override(self, **data):
        path = self.base / "policy.json"
        path.write_text(json.dumps(data))
        path.chmod(0o600)

    def test_clean_install_and_doctor(self):
        self.cli(MANAGE, "doctor")
        self.assertFalse((self.home / ".agents").exists())
        self.assertEqual(self.pick("coordinate", "--init")["decision"], "manual")
        self.assertEqual(self.pick("backend")["candidates"][0]["model"], "gpt-6.2-sol")
        cfg = self.base / "doctor.toml"
        cfg.write_text('clients = ["codex", "gemini"]')
        cfg.chmod(0o600)
        out = self.cli(MANAGE, "doctor", "--live")
        self.assertIn("gemini.policy pass", out)
        self.assertIn("codex.policy pass", out)
        self.assertFalse((self.home / ".agents").exists())

    def test_review(self):
        self.cli(PICK, "review", code=2)
        self.cli(PICK, "review", "--parent-authored", "--parent", "unknown", code=2)
        self.assertEqual(
            self.pick("review", "--parent-authored", "--parent", "gemini-4-neon")[
                "candidates"
            ][0]["family"],
            "openai",
        )
        self.assertEqual(
            self.pick("review", "--author", "google", "--author", "openai", code=1)[
                "decision"
            ],
            "hold",
        )
        self.assertEqual(
            self.pick("review", "--author", "openai", "--pin", "gpt-6.3-astra", code=1)[
                "candidates"
            ],
            [],
        )

    def test_family_and_quota(self):
        self.override(family_preference_tasks=["backend"])
        args = ["backend", "--parent", "gemini-4-neon"]
        self.assertEqual(self.pick(*args)["candidates"][0]["family"], "google")
        self.env["PCT"] = "30"
        self.assertEqual(
            self.pick(*args, "--remaining", "gemini=90")["candidates"][0]["family"],
            "openai",
        )
        self.env["PCT"] = "16"
        self.assertEqual(
            self.pick("review", "--author", "openai")["candidates"][0]["family"],
            "google",
        )
        self.assertFalse(
            self.pick(*args, "--remaining", "codex=0", code=1)["candidates"]
        )
        self.env["PCT"] = "5"
        self.assertFalse(
            self.pick("review", "--author", "openai", code=1)["candidates"]
        )

    def test_restricted_host(self):
        catalog = json.loads((PICK.parent / "defaults.json").read_text())["models"]
        catalog["sol"][4] = "elsewhere"
        self.override(host="local", models=catalog)
        self.assertEqual(self.pick("backend")["candidates"][0]["family"], "google")
        self.assertFalse(
            self.pick("backend", "--pin", "gpt-6.2-sol", code=1)["candidates"]
        )
        (self.home / "agy").unlink()
        self.assertFalse(self.pick("backend", code=1)["candidates"])

    def test_client_selection(self):
        self.config.write_text(
            self.config.read_text().replace('"codex", "gemini"', '"codex"')
        )
        self.assertEqual(
            [c["family"] for c in self.pick("backend")["candidates"]], ["openai"]
        )
        self.assertFalse(
            self.pick("review", "--author", "openai", code=1)["candidates"]
        )

    def test_partial_account_is_not_a_complete_balance(self):
        cli = self.home / "orca-ide"
        cli.write_text(
            f"#!{sys.executable}\n"
            + """import time,json,sys
assert sys.argv[1:]==["account","list","--json"]
now=time.time()*1000
row=dict(provider="codex",status="ok",updatedAt=now,usageMetadata=dict(readingAccount=dict(runtime="host",accountId="private-id")),weekly=dict(usedPercent=70,resetsAt=now+100000))
print(json.dumps(dict(ok=True,result=dict(codex=dict(activeAccountId="private-id"),rateLimits=dict(codex=row)))))
"""
        )
        cli.chmod(0o700)
        self.env["ORCA_CLI_COMMAND"] = str(cli)
        output = self.pick("backend", "--remaining", "codex=95")
        self.assertEqual(output["remaining_percent"]["codex"], 30)
        self.assertEqual(output["quota_sources"]["codex"]["status"], "partial")
        self.assertNotIn("private-id", json.dumps(output))
        self.override(require_quota=["codex"])
        self.assertFalse(
            self.pick("backend", "--exclude", "gemini", code=1)["candidates"]
        )

    def test_required_quota(self):
        self.override(require_quota=["codex"])
        self.assertEqual(
            self.pick(
                "backend", "--remaining", "codex=90", "--exclude", "gemini", code=1
            )["decision"],
            "hold",
        )
        self.override(require_quota=["codx"])
        self.cli(MANAGE, "doctor", code=2)

    def test_bad_profile(self):
        for data in (
            {"critical_percent": 0},
            {"routes": {"review": ["worker", "high", "astra"]}},
            {"routes": {"coordinate": ["worker", "medium", "astra"]}},
            {"routes": {"backend": ["worker", "low", "typo"]}},
            {"family_preference_tasks": ["review"]},
            {"wrong_key": "bad"},
        ):
            self.override(**data)
            self.cli(MANAGE, "doctor", code=2)
            self.cli(PICK, "backend", code=1)

    def test_probe_adapter_does_not_rank_main(self):
        result = json.loads(self.cli(PROBE, "coordinate"))
        self.assertEqual(result["scope"], "doctor-only")
        self.assertEqual(len(result["candidates"]), 2)
        self.assertFalse(self.pick("coordinate")["candidates"])
