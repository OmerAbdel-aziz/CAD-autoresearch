"""Pure tests for OFAT enumeration and the dry-run campaign report."""

import subprocess
import sys
import unittest
from pathlib import Path

from fan_autoresearch.config import parse_config
from fan_autoresearch.evaluation.report import geometry_hash
from fan_autoresearch.engine.campaign import dry_run_report, enumerate_ofat
from fan_autoresearch.engine.design_space import baseline_point, load_design_space

ROOT = Path(__file__).resolve().parents[2]
SPACE_PATH = ROOT / "fan_autoresearch" / "configs" / "design_space_b0.json"
B0_HASH = "sha256:4b784399588b6537fb9993bc71a623c5ac99bed1cc5824b0b83816786aa3b264"


class TestOfatEnumeration(unittest.TestCase):
    def setUp(self):
        self.space = load_design_space(SPACE_PATH)
        self.baseline = baseline_point(self.space)
        self.candidates = enumerate_ofat(self.space, "C1")

    def test_returns_baseline_plus_fourteen_variants(self):
        self.assertEqual(len(self.candidates), 15)
        self.assertEqual(self.candidates[0].experiment_id, "B0")
        self.assertEqual(self.candidates[0].authoritative_parameters, self.baseline)
        self.assertEqual(
            [c.experiment_id for c in self.candidates[1:]],
            [f"C1-{i:03d}" for i in range(1, 15)],
        )

    def test_variants_are_sorted_by_parameter_id_with_low_then_high(self):
        changed = [(list(c.parameter_changes)[0], list(c.parameter_changes.values())[0]["to"])
                   for c in self.candidates[1:]]

        expected_ids = sorted(self.baseline)
        self.assertEqual([key for key, _ in changed][::2], expected_ids)
        self.assertEqual([key for key, _ in changed][1::2], expected_ids)
        self.assertEqual(
            changed[0], ("airfoil.camber_position", 0.30)
        )
        self.assertEqual(
            changed[1], ("airfoil.camber_position", 0.50)
        )

    def test_each_variant_changes_exactly_one_parameter(self):
        for candidate in self.candidates[1:]:
            changes = candidate.parameter_changes
            self.assertEqual(len(changes), 1)
            path = next(iter(changes))
            for key, value in self.baseline.items():
                if key == path:
                    continue
                self.assertAlmostEqual(candidate.authoritative_parameters[key], value)

    def test_enumeration_is_deterministic(self):
        again = enumerate_ofat(self.space, "C1")
        self.assertEqual(self.candidates, again)


class TestDryRunReport(unittest.TestCase):
    def test_report_has_all_fifteen_points_with_configs_and_hashes(self):
        report = dry_run_report(SPACE_PATH, "C1")

        entries = report["entries"]
        self.assertEqual(report["total"], 15)
        self.assertEqual(len(entries), 15)
        self.assertEqual(entries[0]["experiment_id"], "B0")
        self.assertEqual(entries[0]["geometry_hash"], B0_HASH)
        for entry in entries:
            self.assertIn("configuration", entry)
            self.assertIn("config_valid", entry)
            self.assertIn("geometry_hash", entry)
            if entry["config_valid"]:
                self.assertTrue(entry["geometry_hash"].startswith("sha256:"))

    def test_report_records_config_invalid_variants_without_crashing(self):
        report = dry_run_report(SPACE_PATH, "C1")

        invalid = [e for e in report["entries"] if not e["config_valid"]]
        self.assertTrue(invalid)
        for entry in invalid:
            self.assertIsNone(entry["geometry_hash"])
            self.assertTrue(entry["config_error"])

    def test_dry_run_cli_writes_nothing_and_exits_zero(self):
        completed = subprocess.run(
            [sys.executable, str(ROOT / "fan_autoresearch" / "scripts" / "run_campaign.py"),
             "--dry-run"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("15", completed.stdout)
        self.assertIn("C1-014", completed.stdout)


if __name__ == "__main__":
    unittest.main()
