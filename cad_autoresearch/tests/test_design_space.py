"""Pure tests for the M2 design-space model."""

import json
import unittest
from pathlib import Path

from cad_autoresearch.engine.design_space import (
    DesignSpaceError,
    baseline_point,
    build_config,
    load_design_space,
    mutate,
    parse_design_space,
    validate_point,
)
from cad_autoresearch.config import parse_config

CONFIGS = Path(__file__).resolve().parents[1] / "configs"
SPACE_PATH = CONFIGS / "design_space_b0.json"

EXPECTED_PARAMETERS = {
    "airfoil.max_camber": (0.02, 0.06, "fraction"),
    "airfoil.max_thickness": (0.08, 0.16, "fraction"),
    "airfoil.camber_position": (0.30, 0.50, "fraction"),
    "blade.root_pitch_deg": (25.0, 45.0, "deg"),
    "blade.tip_pitch_deg": (10.0, 30.0, "deg"),
    "blade.root_chord_mm": (7.0, 11.0, "mm"),
    "blade.tip_chord_mm": (4.0, 7.0, "mm"),
}

EXPECTED_BASELINE_POINT = {
    "airfoil.max_camber": 0.04,
    "airfoil.max_thickness": 0.12,
    "airfoil.camber_position": 0.40,
    "blade.root_pitch_deg": 35.0,
    "blade.tip_pitch_deg": 20.0,
    "blade.root_chord_mm": 9.0,
    "blade.tip_chord_mm": 5.5,
}


class TestDesignSpaceLoading(unittest.TestCase):
    def test_bundled_design_space_loads_with_seven_bounded_parameters(self):
        space = load_design_space(SPACE_PATH)

        self.assertEqual(space.schema_version, "design-space-v1")
        self.assertEqual(space.strategy, "ofat")
        self.assertEqual(space.baseline_config.name, "baseline_b0.json")
        self.assertTrue((CONFIGS / space.baseline_config).is_file())
        self.assertEqual(len(space.parameters), 7)
        self.assertEqual(
            {p.id for p in space.parameters}, set(EXPECTED_PARAMETERS)
        )
        for parameter in space.parameters:
            self.assertEqual(parameter.path, parameter.id)
            low, high, unit = EXPECTED_PARAMETERS[parameter.id]
            self.assertAlmostEqual(parameter.min, low)
            self.assertAlmostEqual(parameter.max, high)
            self.assertEqual(parameter.unit, unit)
        self.assertEqual(space.fixed_parameters["rotor.diameter_mm"], 36.0)
        self.assertEqual(space.fixed_parameters["rotor.blade_count"], 5)
        self.assertEqual(
            space.fixed_parameters["operating.rpm"], 5000.0
        )
        self.assertEqual(space.fixed_parameters["blade.station_fractions"], [
            0.0, 0.25, 0.5, 0.75, 1.0
        ])
        self.assertIn("airfoil.designation", space.derived_fields)
        self.assertIn("blade.stations", space.derived_fields)

    def test_baseline_point_is_read_from_baseline_config(self):
        space = load_design_space(SPACE_PATH)

        point = baseline_point(space)

        self.assertEqual(set(point), set(EXPECTED_BASELINE_POINT))
        for key, expected in EXPECTED_BASELINE_POINT.items():
            self.assertAlmostEqual(point[key], expected)

    def test_parameter_specs_do_not_duplicate_baseline_values(self):
        space = load_design_space(SPACE_PATH)

        for parameter in space.parameters:
            self.assertNotIn("baseline", vars(parameter))


class TestMutationAndDerivedFields(unittest.TestCase):
    def setUp(self):
        self.space = load_design_space(SPACE_PATH)
        self.baseline = baseline_point(self.space)

    def test_mutate_returns_a_new_point_with_one_change(self):
        changed = mutate(self.baseline, "airfoil.max_camber", 0.02)

        self.assertIsNot(changed, self.baseline)
        self.assertAlmostEqual(changed["airfoil.max_camber"], 0.02)
        self.assertAlmostEqual(self.baseline["airfoil.max_camber"], 0.04)
        for key in self.baseline:
            if key != "airfoil.max_camber":
                self.assertEqual(changed[key], self.baseline[key])

    def test_validate_point_rejects_out_of_bounds_value(self):
        point = mutate(self.baseline, "airfoil.max_camber", 0.01)

        with self.assertRaises(DesignSpaceError):
            validate_point(self.space, point)

    def test_build_config_is_byte_identical_for_baseline_point(self):
        built = build_config(self.space, self.baseline)
        original = json.loads((CONFIGS / "baseline_b0.json").read_text(encoding="utf-8"))

        self.assertEqual(built, original)

    def test_airfoil_mutation_changes_label_but_not_stations(self):
        point = mutate(self.baseline, "airfoil.max_camber", 0.02)

        built = build_config(self.space, point)

        self.assertAlmostEqual(built["airfoil"]["max_camber"], 0.02)
        self.assertNotEqual(built["airfoil"]["designation"], "4412")
        self.assertEqual(built["blade"]["stations"],
            json.loads((CONFIGS / "baseline_b0.json").read_text(encoding="utf-8"))["blade"]["stations"])

    def test_chord_mutation_recomputes_stations_and_keeps_label(self):
        point = mutate(self.baseline, "blade.root_chord_mm", 7.0)

        built = build_config(self.space, point)

        self.assertEqual(built["airfoil"]["designation"], "4412")
        self.assertEqual(built["blade"]["root_chord_mm"], 7.0)
        self.assertAlmostEqual(built["blade"]["stations"][0]["chord_mm"], 7.0)
        self.assertAlmostEqual(built["blade"]["stations"][2]["chord_mm"], 6.25)
        self.assertEqual(built["blade"]["stations"][-1]["chord_mm"], 5.5)

    def test_built_config_passes_existing_config_validation(self):
        built = build_config(
            self.space, mutate(self.baseline, "blade.tip_pitch_deg", 25.0)
        )

        config = parse_config(built)
        self.assertEqual(config.name, "B0")
        self.assertEqual(config.blade.tip_pitch_deg, 25.0)


class TestDesignSpaceValidation(unittest.TestCase):
    @staticmethod
    def _data():
        return json.loads(SPACE_PATH.read_text(encoding="utf-8"))

    def test_min_at_or_above_max_is_rejected(self):
        data = self._data()
        data["parameters"][0]["min"] = 0.07

        with self.assertRaises(DesignSpaceError) as caught:
            parse_design_space(data, CONFIGS)

        self.assertTrue(any("min" in err for err in caught.exception.errors))

    def test_baseline_outside_bounds_is_rejected(self):
        data = self._data()
        data["parameters"][0]["min"] = 0.05

        with self.assertRaises(DesignSpaceError) as caught:
            parse_design_space(data, CONFIGS)

        self.assertTrue(any("baseline" in err for err in caught.exception.errors))

    def test_duplicate_parameter_ids_are_rejected(self):
        data = self._data()
        data["parameters"][1]["id"] = data["parameters"][0]["id"]

        with self.assertRaises(DesignSpaceError) as caught:
            parse_design_space(data, CONFIGS)

        self.assertTrue(any("duplicate" in err for err in caught.exception.errors))

    def test_missing_parameter_section_is_rejected(self):
        data = self._data()
        del data["parameters"]

        with self.assertRaises(DesignSpaceError):
            parse_design_space(data, CONFIGS)


if __name__ == "__main__":
    unittest.main()
