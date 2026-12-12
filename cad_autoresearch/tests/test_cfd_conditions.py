"""Pure tests for M4 CFD operating conditions."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.cfd.conditions import (
    CfdConfigError,
    load_cfd_conditions,
    operating_points,
    parse_cfd_conditions,
)
from cad_autoresearch.config import load_config

CONFIGS = Path(__file__).resolve().parents[1] / "configs"
CFD_PATH = CONFIGS / "cfd_b0.json"
FAN_PATH = CONFIGS / "baseline_b0.json"


class TestCfdConditions(unittest.TestCase):
    def setUp(self):
        self.conditions = load_cfd_conditions(CFD_PATH)
        self.config = load_config(FAN_PATH)

    def test_defaults_load(self):
        self.assertEqual(self.conditions.schema_version, "cfd-conditions-v1")
        self.assertAlmostEqual(self.conditions.air_density_kg_m3, 1.2)
        self.assertAlmostEqual(self.conditions.nu_m2_s, 1.5e-5)
        self.assertEqual(self.conditions.solver, "simpleFoam")
        self.assertEqual(self.conditions.rotating_zone, "MRF")
        self.assertAlmostEqual(self.conditions.mesh_tolerance, 0.05)
        self.assertEqual(len(self.conditions.inlet_velocities_m_s), 5)

    def test_operating_points_are_deterministic(self):
        points = operating_points(self.config, self.conditions)

        self.assertEqual(len(points), 5)
        self.assertEqual(points, operating_points(self.config, self.conditions))
        for point in points:
            self.assertAlmostEqual(point.rpm, 5000.0)
            self.assertGreater(point.velocity_m_s, 0.0)

    def test_invalid_conditions_are_rejected(self):
        base = json.loads(CFD_PATH.read_text(encoding="utf-8"))
        bad_density = copy.deepcopy(base)
        bad_density["air"]["density_kg_m3"] = 0.0
        bad_velocity = copy.deepcopy(base)
        bad_velocity["operating"]["inlet_velocities_m_s"] = [2.0, 1.0]

        for data in (bad_density, bad_velocity):
            with self.subTest(data=data), self.assertRaises(CfdConfigError):
                parse_cfd_conditions(data)

    def test_temporary_config_path_loads(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "cfd.json"
            path.write_text(CFD_PATH.read_text(encoding="utf-8"), encoding="utf-8")
            self.assertEqual(load_cfd_conditions(path).solver, "simpleFoam")


if __name__ == "__main__":
    unittest.main()
