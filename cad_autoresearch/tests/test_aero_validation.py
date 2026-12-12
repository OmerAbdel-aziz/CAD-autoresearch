"""Pure tests for M3 validation cases."""

import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.aero.validation import validate_aero_result
from cad_autoresearch.config import load_config
from cad_autoresearch.engine.evaluator import EvaluationResult

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "baseline_b0.json"


def fake_runner(request):
    from cad_autoresearch.aero.xfoil_lib import XfoilPoint

    return XfoilPoint(cl=0.001, cd=0.01, cm=0.0, converged=True, log="fake.log")


def result(failures=None):
    return EvaluationResult(
        status="fail" if failures else "pass",
        checks=(),
        measurements={"stations": {"s00": {"re": 2200.0, "polars": []}}},
        limitations=("2D section analysis only; no full-fan performance claim.",),
        failure_reason=failures,
        provenance={"name": "xfoil-2d"},
    )


class TestAeroValidation(unittest.TestCase):
    def setUp(self):
        self.config = load_config(CONFIG)

    def test_validation_report_has_required_checks(self):
        report = validate_aero_result(self.config, result(), runner=fake_runner)

        ids = {check["id"] for check in report["checks"]}
        self.assertEqual(
            ids,
            {"aero.geometry", "aero.symmetry", "aero.convergence", "aero.reference"},
        )
        self.assertIn("status", report)
        self.assertTrue(report["limitations"])

    def test_reference_check_is_explicitly_skipped(self):
        report = validate_aero_result(self.config, result(), runner=fake_runner)

        reference = next(c for c in report["checks"] if c["id"] == "aero.reference")
        self.assertEqual(reference["status"], "skip")
        self.assertIn("no trusted", reference["message"].lower())

    def test_convergence_failure_is_reported(self):
        report = validate_aero_result(
            self.config, result(["s00 alpha=1.0: XFOIL did not converge"]),
            runner=fake_runner,
        )

        convergence = next(c for c in report["checks"] if c["id"] == "aero.convergence")
        self.assertEqual(convergence["status"], "fail")
        self.assertEqual(report["status"], "fail")

    def test_symmetry_check_uses_forced_symmetric_profile(self):
        report = validate_aero_result(self.config, result(), runner=fake_runner)

        symmetry = next(c for c in report["checks"] if c["id"] == "aero.symmetry")
        self.assertEqual(symmetry["status"], "pass")
        self.assertAlmostEqual(symmetry["actual"], 0.001)


if __name__ == "__main__":
    unittest.main()
