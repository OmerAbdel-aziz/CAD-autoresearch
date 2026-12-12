"""Pure tests for the OpenFOAM evaluator contract."""

import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.cfd.openfoam_adapter import CfdPoint, OpenFoamEvaluator
from cad_autoresearch.config import load_config
from cad_autoresearch.engine.evaluator import Evaluator

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


def fake_runner(request):
    velocity = request["velocity_m_s"]
    return CfdPoint(
        flow_m3_s=0.001134 * velocity,
        pressure_pa=12.0 * velocity,
        torque_nm=0.01 * velocity,
        converged=velocity != 2.0,
        log=str(Path(request["case_dir"]) / "solver.log"),
    )


class TestOpenFoamAdapter(unittest.TestCase):
    def setUp(self):
        self.config = load_config(CONFIGS / "baseline_b0.json")
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def evaluator(self):
        return OpenFoamEvaluator(
            conditions_path=CONFIGS / "cfd_b0.json", runner=fake_runner
        )

    def test_satisfies_evaluator_protocol(self):
        self.assertIsInstance(self.evaluator(), Evaluator)

    def test_returns_fan_curve_and_provenance(self):
        result = self.evaluator().evaluate(self.config, self.dir)

        self.assertEqual(result.status, "fail")  # one point fails at 2.0 m/s
        curve = result.measurements["fan_curve"]
        self.assertEqual(len(curve), 5)
        self.assertAlmostEqual(curve[0]["flow_m3_s"], 0.000567)
        self.assertAlmostEqual(curve[0]["pressure_pa"], 6.0)
        self.assertEqual(result.provenance["name"], "openfoam-cfd")
        self.assertEqual(result.provenance["protocol_version"], "evaluator-v1")
        self.assertTrue((self.dir / "cases" / "case_000").is_dir())

    def test_failed_point_is_preserved(self):
        result = self.evaluator().evaluate(self.config, self.dir)

        self.assertTrue(any("2.0" in reason for reason in result.failure_reason))
        convergence = next(c for c in result.checks if c["id"] == "cfd.convergence")
        self.assertEqual(convergence["status"], "fail")

    def test_limitations_deny_measurement_and_ranking(self):
        result = self.evaluator().evaluate(self.config, self.dir)

        self.assertTrue(any("no measurement" in item for item in result.limitations))
        self.assertTrue(any("no ranking" in item for item in result.limitations))


if __name__ == "__main__":
    unittest.main()
