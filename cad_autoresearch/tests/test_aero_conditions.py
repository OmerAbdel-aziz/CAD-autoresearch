"""Pure tests for M3 operating-condition calculations."""

import copy
import json
import unittest
from pathlib import Path

from cad_autoresearch.aero.conditions import (
    AeroConfigError,
    aoa_sweep,
    load_aero_conditions,
    parse_aero_conditions,
    station_conditions,
)
from cad_autoresearch.config import load_config

CONFIGS = Path(__file__).resolve().parents[1] / "configs"
AERO_PATH = CONFIGS / "aero_b0.json"
FAN_PATH = CONFIGS / "baseline_b0.json"


class TestAeroConditions(unittest.TestCase):
    def setUp(self):
        self.conditions = load_aero_conditions(AERO_PATH)
        self.config = load_config(FAN_PATH)

    def test_defaults_load(self):
        self.assertEqual(self.conditions.schema_version, "aero-conditions-v1")
        self.assertAlmostEqual(self.conditions.nu_m2_s, 1.5e-5)
        self.assertAlmostEqual(self.conditions.aoa_min_deg, -5.0)
        self.assertAlmostEqual(self.conditions.aoa_max_deg, 15.0)
        self.assertAlmostEqual(self.conditions.aoa_step_deg, 1.0)
        self.assertEqual(self.conditions.ncrit, 9)

    def test_station_reynolds_are_computed_from_rpm_radius_and_chord(self):
        stations = station_conditions(self.config, self.conditions)

        self.assertEqual(len(stations), 5)
        self.assertAlmostEqual(stations[0].radius_mm, 7.0)
        self.assertAlmostEqual(stations[-1].radius_mm, 18.0)
        self.assertAlmostEqual(stations[0].speed_m_s, 3.6652, delta=0.01)
        self.assertAlmostEqual(stations[0].re, 2199.1, delta=5.0)
        self.assertAlmostEqual(stations[-1].speed_m_s, 9.4248, delta=0.01)
        self.assertAlmostEqual(stations[-1].re, 3455.8, delta=5.0)

    def test_aoa_sweep_is_deterministic_and_inclusive(self):
        sweep = aoa_sweep(self.conditions)

        self.assertEqual(len(sweep), 21)
        self.assertAlmostEqual(sweep[0], -5.0)
        self.assertAlmostEqual(sweep[-1], 15.0)
        self.assertAlmostEqual(sweep[1] - sweep[0], 1.0)
        self.assertEqual(sweep, aoa_sweep(self.conditions))
        self.assertTrue(all(round(value, 10) == value for value in sweep))

    def test_invalid_conditions_are_rejected(self):
        base = json.loads(AERO_PATH.read_text(encoding="utf-8"))
        bad_viscosity = copy.deepcopy(base)
        bad_viscosity["air"]["kinematic_viscosity_m2_s"] = 0.0
        bad_sweep = copy.deepcopy(base)
        bad_sweep["aoa"]["min_deg"] = 20.0

        for data in (bad_viscosity, bad_sweep):
            with self.subTest(data=data), self.assertRaises(AeroConfigError):
                parse_aero_conditions(data)


if __name__ == "__main__":
    unittest.main()
