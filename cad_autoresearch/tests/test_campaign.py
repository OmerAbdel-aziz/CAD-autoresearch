"""Pure tests for OFAT enumeration and the dry-run campaign report."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cad_autoresearch.config import parse_config
from cad_autoresearch.evaluation.report import geometry_hash
from cad_autoresearch.engine.campaign import dry_run_report, enumerate_ofat, run_campaign
from cad_autoresearch.engine.design_space import baseline_point, load_design_space
from cad_autoresearch.engine.store import load_index, query

ROOT = Path(__file__).resolve().parents[2]
SPACE_PATH = ROOT / "cad_autoresearch" / "configs" / "design_space_b0.json"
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
            [sys.executable, str(ROOT / "cad_autoresearch" / "scripts" / "run_campaign.py"),
             "--dry-run"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("15", completed.stdout)
        self.assertIn("C1-014", completed.stdout)


def fake_generate(*, config_path, output_dir, experiments_dir, experiment_name, **kwargs):
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    status = "fail" if experiment_name == "C1-003" else "pass"
    payload = {
        "status": status,
        "checks": [{"id": "geometry.valid", "status": status, "message": "solid validity"}],
        "measurements": {"envelope_clearance_mm": 0.8},
        "limitations": ["geometry-only"],
        "generator": {"name": "cad_autoresearch", "version": "0.1.0"},
    }
    (out / "validation.json").write_text(json.dumps(payload), encoding="utf-8")
    return None


class TestCampaignRunner(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.experiments = self.root / "experiments"
        self.exports = self.root / "exports"

    def tearDown(self):
        self.temp.cleanup()

    def run_campaign(self, **kwargs):
        return run_campaign(
            SPACE_PATH,
            "C1",
            experiments_dir=self.experiments,
            exports_dir=self.exports,
            **kwargs,
        )

    def test_records_valid_and_invalid_and_writes_report(self):
        with patch(
            "cad_autoresearch.engine.campaign.generate_design", side_effect=fake_generate
        ):
            report = self.run_campaign()

        records = query(self.experiments)
        self.assertEqual(len(records), 14)
        self.assertEqual(report["total"], 15)
        self.assertEqual(report["summary"]["valid"], 10)
        self.assertEqual(report["summary"]["invalid"], 4)
        invalid = [
            r for r in records if r["decision"] == "invalid" and r["status"] == "completed"
        ]
        self.assertEqual([r["experiment_id"] for r in invalid], ["C1-003"])
        for record in records:
            self.assertIn(record["decision"], {"valid", "invalid"})
            if record["status"] == "completed":
                self.assertTrue(record["geometry_hash"].startswith("sha256:"))

    def test_config_invalid_variants_are_preserved_without_cad(self):
        with patch(
            "cad_autoresearch.engine.campaign.generate_design", side_effect=fake_generate
        ) as generator:
            self.run_campaign()

        called = {call.kwargs["experiment_name"] for call in generator.call_args_list}
        self.assertNotIn("C1-005", called)
        records = {r["experiment_id"]: r for r in query(self.experiments)}
        bad = records["C1-005"]
        self.assertEqual(bad["status"], "failed")
        self.assertEqual(bad["decision"], "invalid")
        self.assertTrue(bad["failure_reason"])

    def test_rerun_is_idempotent(self):
        with patch(
            "cad_autoresearch.engine.campaign.generate_design", side_effect=fake_generate
        ) as first:
            first_report = self.run_campaign()
        with patch(
            "cad_autoresearch.engine.campaign.generate_design", side_effect=fake_generate
        ) as second:
            second_report = self.run_campaign()

        self.assertEqual(first_report["summary"], second_report["summary"])
        self.assertEqual(first_report["entries"], second_report["entries"])
        self.assertEqual(second.call_count, 0)

    def test_resume_runs_only_pending_experiments(self):
        with patch(
            "cad_autoresearch.engine.campaign.generate_design", side_effect=fake_generate
        ) as first:
            self.run_campaign(max_experiments=2)
        self.assertEqual(first.call_count, 2)

        with patch(
            "cad_autoresearch.engine.campaign.generate_design", side_effect=fake_generate
        ) as second:
            self.run_campaign()
        self.assertEqual(second.call_count, 9)

    def test_force_archives_campaign_instead_of_deleting(self):
        with patch(
            "cad_autoresearch.engine.campaign.generate_design", side_effect=fake_generate
        ):
            self.run_campaign(max_experiments=1)
            self.run_campaign(force=True, max_experiments=1)

        backups = list(self.experiments.glob("C1.backup.*"))
        self.assertTrue(backups)
        self.assertTrue((backups[0] / "C1-001" / "experiment.json").is_file())

        records = query(self.experiments)
        self.assertEqual(len(records), 1)
        self.assertNotIn(".backup.", records[0]["artifacts"]["preview_png"])
        self.assertEqual(list(self.exports.glob("C1-014.backup.*")), [])
        report = json.loads((self.experiments / "C1" / "report.json").read_text())
        pending = [entry for entry in report["entries"] if entry["status"] == "pending"]
        self.assertEqual(len(pending), 13)

    def test_runner_selects_xfoil_evaluator_by_name(self):
        with patch(
            "cad_autoresearch.engine.campaign.generate_design", side_effect=fake_generate
        ), patch("cad_autoresearch.engine.campaign.XfoilEvaluator") as xfoil:
            xfoil.return_value.protocol_version = "evaluator-v1"
            xfoil.return_value.name = "xfoil-2d"
            xfoil.return_value.version = "0.1.0"
            report = self.run_campaign(evaluator_name="xfoil-2d", max_experiments=1)

        xfoil.assert_called_once_with()
        self.assertEqual(report["evaluator"], "xfoil-2d")
        index = load_index(self.experiments)
        self.assertEqual(index["campaigns"]["C1"]["evaluator"], "xfoil-2d")

    def test_runner_selects_openfoam_evaluator_by_name(self):
        with patch(
            "cad_autoresearch.engine.campaign.generate_design", side_effect=fake_generate
        ), patch("cad_autoresearch.engine.campaign.OpenFoamEvaluator") as foam:
            foam.return_value.protocol_version = "evaluator-v1"
            foam.return_value.name = "openfoam-cfd"
            foam.return_value.version = "0.1.0"
            report = self.run_campaign(evaluator_name="openfoam-cfd", max_experiments=1)

        foam.assert_called_once_with()
        self.assertEqual(report["evaluator"], "openfoam-cfd")

    def test_unknown_evaluator_name_is_rejected(self):
        with self.assertRaises(ValueError):
            self.run_campaign(evaluator_name="does-not-exist", max_experiments=1)

    def test_report_explicitly_denies_performance_ranking(self):
        with patch(
            "cad_autoresearch.engine.campaign.generate_design", side_effect=fake_generate
        ):
            report = self.run_campaign()

        self.assertTrue(
            any("no aerodynamic or acoustic ranking" in item for item in report["limitations"])
        )
        report_path = self.experiments / "C1" / "report.json"
        self.assertTrue(report_path.is_file())
        self.assertEqual(
            json.loads(report_path.read_text(encoding="utf-8"))["campaign_id"], "C1"
        )


if __name__ == "__main__":
    unittest.main()
