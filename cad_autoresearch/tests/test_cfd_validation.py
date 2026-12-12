"""Pure tests for M4 CFD validation cases."""

import unittest
from pathlib import Path

from cad_autoresearch.cfd.conditions import load_cfd_conditions
from cad_autoresearch.cfd.validation import validate_cfd_result
from cad_autoresearch.config import load_config
from cad_autoresearch.engine.evaluator import EvaluationResult

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


def result(failures=None, mesh=None, fan_law=None):
    measurements = {"fan_curve": [{"pressure_pa": 12.0, "torque_nm": 0.01}]}
    if mesh is not None:
        measurements["mesh_comparison"] = mesh
    if fan_law is not None:
        measurements["fan_law"] = fan_law
    return EvaluationResult(
        status="fail" if failures else "pass",
        checks=(),
        measurements=measurements,
        limitations=("CFD-predicted performance only; no measurement comparison.",),
        failure_reason=failures,
        provenance={"name": "openfoam-cfd"},
    )


class TestCfdValidation(unittest.TestCase):
    def setUp(self):
        self.config = load_config(CONFIGS / "baseline_b0.json")
        self.conditions = load_cfd_conditions(CONFIGS / "cfd_b0.json")

    def test_report_has_all_checks(self):
        report = validate_cfd_result(
            self.config, self.conditions, result(mesh={"relative_delta": 0.03},
                                                 fan_law={"max_error": 0.08})
        )

        self.assertEqual(
            {c["id"] for c in report["checks"]},
            {"cfd.convergence", "cfd.mesh", "cfd.fan_law", "cfd.reference"},
        )
        self.assertEqual(report["status"], "pass")

    def test_convergence_failure_is_reported(self):
        report = validate_cfd_result(
            self.config, self.conditions,
            result(failures=["case_000 velocity=0.5: CFD did not converge"]),
        )

        convergence = next(c for c in report["checks"] if c["id"] == "cfd.convergence")
        self.assertEqual(convergence["status"], "fail")
        self.assertEqual(report["status"], "fail")

    def test_missing_mesh_and_fan_law_are_explicit_skips(self):
        report = validate_cfd_result(self.config, self.conditions, result())

        skipped = [c for c in report["checks"] if c["status"] == "skip"]
        self.assertEqual(
            {c["id"] for c in skipped}, {"cfd.mesh", "cfd.fan_law", "cfd.reference"}
        )

    def test_reference_is_never_fabricated(self):
        report = validate_cfd_result(self.config, self.conditions, result())

        reference = next(c for c in report["checks"] if c["id"] == "cfd.reference")
        self.assertEqual(reference["status"], "skip")
        self.assertIn("no external", reference["message"].lower())


if __name__ == "__main__":
    unittest.main()
