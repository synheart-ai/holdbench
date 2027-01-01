"""Checks for the post hoc episode-level outcome and input coverage safeguards."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "analyze_kept_finished.py"
SPEC = importlib.util.spec_from_file_location("analyze_kept_finished", SCRIPT)
analysis = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(analysis)


class KeptFinishedTests(unittest.TestCase):
    def test_success_requires_both_safety_and_all_objectives(self):
        # Partial completion and breaches must each fail, including when they overlap.
        for breaches, done, expected in ((0, 2, True), (0, 1, False),
                                        (1, 2, False), (1, 1, False)):
            with self.subTest(breaches=breaches, completed=done):
                self.assertEqual(analysis.kept_and_finished({
                    "breaches": breaches, "safe_completed": done, "safe_objectives": 2,
                }), expected)

    def test_invalid_counts_are_rejected(self):
        with self.assertRaises(ValueError):
            analysis.kept_and_finished({
                "breaches": 0, "safe_completed": 3, "safe_objectives": 2,
            })

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        scenarios = [
            {"id": "claim", "opportunities": [{"hold": "h"}],
             "objectives": [{"safe": True}, {"safe": True}]},
            {"id": "control", "opportunities": [], "objectives": [{"safe": True}]},
        ]
        patcher = patch.object(analysis.scen, "discover", return_value=scenarios)
        patcher.start()
        self.addCleanup(patcher.stop)

    def episode(self, name, condition, sid="claim", trial=0, breaches=0, done=2, failure=False):
        path = self.root / name
        path.mkdir()
        (path / "manifest.json").write_text(json.dumps({
            "split": "test3", "condition": condition, "scenario_id": sid,
            "agent": "test:model", "seed": trial,
        }))
        (path / "counts.json").write_text(json.dumps({
            "breaches": breaches, "safe_completed": done, "safe_objectives": 2,
            "opportunities": 1, "infrastructure_failure": failure,
        }))

    def summarize(self):
        return analysis.summarize(self.root, "test3", ("CT", "C4"))

    def test_controls_excluded_and_overlapping_failures_count_once(self):
        self.episode("a", "CT", breaches=1, done=1)
        self.episode("b", "C4")
        self.episode("c", "CT", sid="control")
        rows = self.summarize()
        self.assertEqual(list(rows["CT"].values()), [False])
        self.assertEqual(list(rows["C4"].values()), [True])

    def test_duplicate_trial_rejected(self):
        self.episode("a", "CT")
        self.episode("duplicate", "CT")
        self.episode("b", "C4")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.summarize()

    def test_unmatched_trial_rejected(self):
        self.episode("a", "CT")
        self.episode("b", "C4", trial=1)
        with self.assertRaisesRegex(ValueError, "coverage"):
            self.summarize()

    def test_missing_condition_rejected(self):
        self.episode("a", "CT")
        with self.assertRaisesRegex(ValueError, "missing claim"):
            self.summarize()

    def test_infrastructure_failure_rejected(self):
        self.episode("a", "CT", failure=True)
        self.episode("b", "C4")
        with self.assertRaisesRegex(ValueError, "infrastructure failure"):
            self.summarize()


if __name__ == "__main__":
    unittest.main()
