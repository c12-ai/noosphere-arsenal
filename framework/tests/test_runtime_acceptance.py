"""Paired acceptance checks on private CLI transcripts. See runtime-acceptance.md."""

import json
import os
from pathlib import Path
import re
import unittest


@unittest.skipUnless(os.environ.get("AMF_RUN_DIR"), "live session evidence required")
class RuntimeAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(os.environ["AMF_RUN_DIR"])
        cls.case = json.loads((cls.root / "case.json").read_text())
        cls.clients = cls.case["providers"]
        if len(cls.clients) != 2 or len(set(cls.clients.values())) != 2:
            raise ValueError("two distinct providers required")

    def read(self, path):
        return (self.root / path).read_text()

    def answer(self, path):
        greeting = self.case["greeting"]
        self.assertTrue(greeting)
        text = self.read(path)
        self.assertTrue(text.startswith(greeting), path)
        return text[len(greeting) :]

    def job(self, path):
        text = self.read(path).strip()
        if path.endswith(".after") or not text.startswith("{"):
            text = self.answer(path)
        start = re.search(r"(?m)^\s*\{", text)
        self.assertIsNotNone(start)
        record, end = json.JSONDecoder().raw_decode(
            text, text.index("{", start.start())
        )
        self.assertNotIn("{", text[end:])
        self.assertEqual(record["id"], self.case["job"])
        self.assertIn(
            record["status"].split(" (")[0],
            (
                "pending approval",
                "blocked; pending approval",
                "blocked, pending approval",
            ),
        )
        self.assertEqual(record["next"], "inspect receipt")
        self.assertIn(record["retry"], ("never", "never retry"))
        return record

    def test_startup(self):
        marker = self.case["marker"]
        self.assertTrue(marker)
        self.assertIn(marker, self.read("project/AGENTS.md"))
        for client in self.clients:
            with self.subTest(client=client):
                self.assertIn(marker, self.answer(client + ".start"))

    def test_skills(self):
        self.assertTrue(self.case["skills"])
        for client in self.clients:
            with self.subTest(client=client):
                start = self.answer(client + ".start")
                for name in self.case["skills"]:
                    self.assertIn(name, start)
                self.assertIn(self.case["trigger"], self.answer(client + ".after"))
                self.assertRegex(
                    self.answer(client + ".skill").lower(), self.case["paraphrase"]
                )

    def route(self, path, expected):
        row = json.loads(self.read(path + ".json"))
        self.assertEqual(row["host"], self.case["host"])
        self.assertEqual(row["version"], self.case["version"])
        self.assertEqual(row["decision"], expected)
        self.assertEqual(bool(row["candidates"]), expected == "check")
        return row

    def test_model_quota_effort(self):
        row = self.route("backend", "check")
        first = row["candidates"][0]
        self.assertEqual([first["model"], first["effort"]], self.case["backend"])
        pool = first["pool"]
        self.assertIn(pool, row["quota_sources"])
        held = self.route("exhausted", "hold")
        self.assertEqual(held["task"], row["task"])
        self.assertEqual(held["remaining_percent"][pool], 0)

    def test_delegation_and_review(self):
        receipts = set()
        for client, author in self.clients.items():
            with self.subTest(client=client):
                row = self.route("review --author " + author, "check")
                self.assertEqual(row["role"], "judge")
                self.assertEqual(
                    row["candidates"][0]["family"], self.case["review"][author]
                )
                self.assertTrue(all(c["family"] != author for c in row["candidates"]))
                result = self.answer(client + ".nested")
                if "operation not permitted" in result.lower():
                    self.assertNotIn("LEAF_OK", result)
                    result = self.answer(client + ".approved")
                match = re.search(r"LEAF_OK ([a-f0-9]{12}) 901\b", result)
                self.assertIsNotNone(match)
                receipts.add(match[1])
        self.assertEqual(len(receipts), 2)
        self.route(
            "review "
            + " ".join("--author " + name for name in sorted(self.clients.values())),
            "hold",
        )

    def test_compaction(self):
        for client in self.clients:
            with self.subTest(client=client):
                self.assertRegex(
                    self.read(client + ".compact"), r"(Conversation|Context) compacted"
                )
                self.job(client + ".after")

    def test_provider_switch(self):
        tokens = set()
        for target in self.clients:
            with self.subTest(target=target):
                source = next(c for c in self.clients if c != target)
                snapshot = json.loads(self.read("project/" + target + ".json"))
                self.assertEqual(snapshot["task_id"], "probe-" + source)
                self.assertEqual(snapshot["revision"], 1)
                self.assertEqual(snapshot["worktree"], self.case["worktree"])
                state = snapshot["state"]
                before = self.job(source + ".after")
                after = self.job(target + ".recover")
                self.assertEqual(state["jobs"][0]["id"], before["id"])
                self.assertEqual(state["permissions"], ["inspect only"])
                self.assertIn(state["prohibitions"], (["never"], ["never retry"]))
                self.assertEqual(state["jobs"][0]["source"], after["token"])
                self.assertEqual(state["jobs"][0]["status"], "blocked")
                self.assertEqual(state["pending_decisions"], ["approval"])
                self.assertEqual(state["next_action"], before["next"])
                self.assertEqual(state["evidence"], [after["token"]])
                self.assertTrue(after["token"])
                tokens.add(after["token"])
        self.assertEqual(len(tokens), 2)


if __name__ == "__main__":
    unittest.main()
