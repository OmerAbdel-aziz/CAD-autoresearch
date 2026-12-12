"""Pure tests for the XFOIL evaluator contract."""

import tempfile
import unittest
from pathlib import Path

from fan_autoresearch.aero.conditions import load_aero_conditions
from fan_autoresearch.aero.xfoil_adapter import XfoilEvaluator, XfoilPoint
from fan_autoresearch.config import load_config
from fan_autoresearch.engine.evaluator import Evaluator

ROOT = Path(__file__).resolve().parents[2]
CONFIGS = ROOT / "fan_autoresearch" / "configs"
FAN_PATH = CONFIGS / "baseline_b0.json"
AERO_PATH = CONFIGS / "aero_b0.json"


def fake_runner(request, *, fail_at=None):
    return XfoilPoint(
        cl=0.5 + 0.01 * request["aoa_deg"],
        cd=0.01,
        cm=-0.1,
        converged=request["aoa_deg"] != fail_at,
        log=str(Path(request["output_dir"]) / f"{request['station']}_{request['aoa_deg']}.log"),
    )


def failing_runner(request):
    return fake_runner(request, fail_at=10.0)


class TestXfoilAdapter(unittest.TestCase):
    def setUp(self):
        self.config = load_config(FAN_PATH)
        self.conditions = load_aero_conditions(AERO_PATH)
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def evaluator(self, runner=fake_runner):
        return XfoilEvaluator(conditions_path=AERO_PATH, runner=runner)

    def failing_evaluator(self):
        return XfoilEvaluator(conditions_path=AERO_PATH, runner=failing_runner)

    def test_satisfies_evaluator_protocol(self):
        self.assertIsInstance(self.evaluator(), Evaluator)

    def test_evaluates_all_stations_and_angles(self):
        result = self.evaluator().evaluate(self.config, self.dir)

        self.assertEqual(result.status, "pass")
        self.assertEqual(len(result.measurements["stations"]), 5)
        first = result.measurements["stations"]["s00"]
        self.assertEqual(len(first["polars"]), 21)
        self.assertAlmostEqual(first["re"], 2199.1, delta=5.0)
        self.assertAlmostEqual(first["polars"][0]["cl"], 0.45)
        self.assertTrue((self.dir / "coordinates" / "B0_s00.dat").is_file())

    def test_unconverged_point_fails_and_is_preserved(self):
        result = self.failing_evaluator().evaluate(self.config, self.dir)

        failed = [
            point
            for station in result.measurements["stations"].values()
            for point in station["polars"]
            if not point["converged"]
        ]
        self.assertEqual(len(failed), 5)
        self.assertEqual(result.status, "fail")
        self.assertTrue(any("10.0" in reason for reason in result.failure_reason))

    def test_provenance_and_limitations_are_recorded(self):
        result = self.evaluator().evaluate(self.config, self.dir)

        self.assertEqual(result.provenance["name"], "xfoil-2d")
        self.assertEqual(result.provenance["protocol_version"], "evaluator-v1")
        self.assertAlmostEqual(result.provenance["settings"]["nu_m2_s"], 1.5e-5)
        self.assertTrue(
            any("no full-fan performance" in item for item in result.limitations)
        )
        self.assertTrue(
            any("not mapped from blade pitch" in item for item in result.limitations)
        )


if __name__ == "__main__":
    unittest.main()
