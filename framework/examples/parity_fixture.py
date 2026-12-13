#!/usr/bin/env python3
"""Synthetic example of the correctness and evidence gate for paired runs."""

import unittest


def eligible_pair(baseline, candidate, required_checks, required_evidence):
    """Require the same predefined checks and evidence to pass in both runs."""
    if not required_checks or not required_evidence:
        return False
    return all(
        all(run.get("checks", {}).get(name) is True for name in required_checks)
        and all(run.get("evidence", {}).get(name) is True for name in required_evidence)
        for run in (baseline, candidate)
    )


class ParityFixture(unittest.TestCase):
    def setUp(self):
        self.checks = {"result-correct", "review-passed"}
        self.evidence = {"test-record", "source-reference"}
        self.baseline = {
            "checks": {name: True for name in self.checks},
            "evidence": {name: True for name in self.evidence},
        }
        self.candidate = {
            "checks": dict(self.baseline["checks"]),
            "evidence": dict(self.baseline["evidence"]),
        }

    def eligible(self):
        return eligible_pair(self.baseline, self.candidate, self.checks, self.evidence)

    def test_matching_success_is_eligible(self):
        self.assertTrue(self.eligible())

    def test_missing_evidence_is_not_eligible(self):
        del self.candidate["evidence"]["test-record"]
        self.assertFalse(self.eligible())

    def test_failed_correctness_is_not_eligible(self):
        self.baseline["checks"]["result-correct"] = False
        self.assertFalse(self.eligible())

    def test_missing_category_is_not_eligible(self):
        for key in ("checks", "evidence"):
            with self.subTest(key=key):
                incomplete = {k: v for k, v in self.baseline.items() if k != key}
                self.assertFalse(
                    eligible_pair(
                        incomplete, self.candidate, self.checks, self.evidence
                    )
                )

    def test_empty_criteria_are_not_eligible(self):
        self.assertFalse(eligible_pair(self.baseline, self.candidate, set(), set()))


if __name__ == "__main__":
    unittest.main()
