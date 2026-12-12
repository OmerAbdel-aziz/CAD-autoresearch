import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.config import (
    ConfigError,
    config_to_dict,
    interpolated_station,
    linear_interpolate,
    load_config,
    parse_config,
)

BASELINE = Path(__file__).resolve().parents[1] / "configs" / "baseline_b0.json"


def baseline_data():
    return json.loads(BASELINE.read_text(encoding="utf-8"))


class TestBaselineConfig(unittest.TestCase):
    def setUp(self):
        self.config = load_config(BASELINE)

    def test_identity_and_units(self):
        self.assertEqual(self.config.name, "B0")
        self.assertEqual(self.config.revision, "baseline")
        self.assertEqual(self.config.units, "mm")
        self.assertEqual(self.config.schema_version, "1.0")

    def test_baseline_parameters(self):
        c = self.config
        self.assertEqual(c.housing.frame_width_mm, 40.0)
        self.assertEqual(c.housing.frame_height_mm, 40.0)
        self.assertEqual(c.housing.frame_depth_mm, 10.0)
        self.assertEqual(c.housing.duct_diameter_mm, 38.0)
        self.assertEqual(c.rotor.diameter_mm, 36.0)
        self.assertEqual(c.rotor.hub_diameter_mm, 14.0)
        self.assertEqual(c.rotor.blade_count, 5)
        self.assertEqual(c.operating.rpm, 5000.0)
        self.assertEqual(c.operating.supply_voltage_v, 12.0)
        self.assertEqual(c.airfoil.designation, "4412")
        self.assertEqual(c.airfoil.max_camber, 0.04)
        self.assertEqual(c.airfoil.camber_position, 0.40)
        self.assertEqual(c.airfoil.max_thickness, 0.12)

    def test_station_table(self):
        expected = [
            (7.0, 9.0, 35.0),
            (9.75, 8.125, 31.25),
            (12.5, 7.25, 27.5),
            (15.25, 6.375, 23.75),
            (18.0, 5.5, 20.0),
        ]
        self.assertEqual(len(self.config.blade.stations), 5)
        for station, (radius, chord, pitch) in zip(self.config.blade.stations, expected):
            self.assertAlmostEqual(station.radius_mm, radius, places=12)
            self.assertAlmostEqual(station.chord_mm, chord, places=12)
            self.assertAlmostEqual(station.pitch_deg, pitch, places=12)

    def test_interpolation_matches_stations(self):
        c = self.config
        interpolated = [
            interpolated_station(
                s.fraction,
                c.blade.root_radius_mm,
                c.blade.tip_radius_mm,
                c.blade.root_chord_mm,
                c.blade.tip_chord_mm,
                c.blade.root_pitch_deg,
                c.blade.tip_pitch_deg,
            )
            for s in c.blade.stations
        ]
        for actual, expected in zip(c.blade.stations, interpolated):
            self.assertAlmostEqual(actual.radius_mm, expected.radius_mm, places=12)
            self.assertAlmostEqual(actual.chord_mm, expected.chord_mm, places=12)
            self.assertAlmostEqual(actual.pitch_deg, expected.pitch_deg, places=12)

    def test_derived_values(self):
        c = self.config
        self.assertAlmostEqual(c.hub_radius_mm, 7.0)
        self.assertAlmostEqual(c.duct_radius_mm, 19.0)
        self.assertAlmostEqual(c.nominal_tip_clearance_mm, 1.0)

    def test_config_to_dict_round_trip(self):
        raw = config_to_dict(self.config)
        self.assertEqual(raw, baseline_data())
        raw["name"] = "mutated"
        self.assertEqual(self.config.name, "B0")


class TestValidationFailures(unittest.TestCase):
    def assert_invalid(self, data, fragment):
        with self.assertRaises(ConfigError) as ctx:
            parse_config(data)
        joined = "\n".join(ctx.exception.errors)
        self.assertIn(fragment, joined)

    def test_missing_required_section(self):
        data = baseline_data()
        del data["rotor"]
        self.assert_invalid(data, "rotor")

    def test_blade_count_out_of_range(self):
        data = baseline_data()
        data["rotor"]["blade_count"] = 1
        self.assert_invalid(data, "rotor.blade_count")

    def test_rotor_diameter_inconsistent(self):
        data = baseline_data()
        data["rotor"]["diameter_mm"] = 35.0
        self.assert_invalid(data, "rotor.diameter_mm")

    def test_duct_too_small_for_rotor(self):
        data = baseline_data()
        data["housing"]["duct_diameter_mm"] = 35.0
        self.assert_invalid(data, "rotor.diameter_mm")

    def test_clearance_below_nominal(self):
        data = baseline_data()
        data["housing"]["duct_diameter_mm"] = 36.5
        self.assert_invalid(data, "nominal tip clearance")

    def test_station_not_linear(self):
        data = baseline_data()
        data["blade"]["stations"][2]["chord_mm"] = 8.0
        self.assert_invalid(data, "linear interpolation")

    def test_designation_is_a_non_authoritative_label(self):
        data = baseline_data()
        data["airfoil"]["max_camber"] = 0.05
        data["airfoil"]["designation"] = "m5.00-p40.0-t12.00"

        config = parse_config(data)

        self.assertEqual(config.airfoil.designation, "m5.00-p40.0-t12.00")
        self.assertAlmostEqual(config.airfoil.max_camber, 0.05)

    def test_minimum_thickness(self):
        data = baseline_data()
        data["airfoil"]["designation"] = "4408"
        data["airfoil"]["max_thickness"] = 0.08
        self.assert_invalid(data, "minimum designed section thickness")

    def test_pitch_out_of_range(self):
        data = baseline_data()
        data["blade"]["root_pitch_deg"] = 95.0
        self.assert_invalid(data, "root_pitch_deg")

    def test_station_fraction_mismatch(self):
        data = baseline_data()
        data["blade"]["stations"][1]["fraction"] = 0.30
        self.assert_invalid(data, "does not match station_fractions")

    def test_units_must_be_mm(self):
        data = baseline_data()
        data["units"] = "m"
        self.assert_invalid(data, "only 'mm'")

    def test_invalid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            path.write_text("{not json", encoding="utf-8")
            with self.assertRaises(ConfigError) as ctx:
                load_config(path)
            self.assertIn("invalid JSON", str(ctx.exception))

    def test_missing_file(self):
        with self.assertRaises(ConfigError) as ctx:
            load_config("/nonexistent/baseline.json")
        self.assertIn("cannot read", str(ctx.exception))


class TestHelpers(unittest.TestCase):
    def test_linear_interpolate(self):
        self.assertAlmostEqual(linear_interpolate(7.0, 18.0, 0.25), 9.75)
        self.assertAlmostEqual(linear_interpolate(9.0, 5.5, 0.75), 6.375)

    def test_parse_does_not_mutate_input(self):
        data = baseline_data()
        original = copy.deepcopy(data)
        parse_config(data)
        self.assertEqual(data, original)

    def test_non_finite_rejected(self):
        data = baseline_data()
        data["blade"]["root_radius_mm"] = math.inf
        with self.assertRaises(ConfigError) as ctx:
            parse_config(data)
        self.assertIn("must be finite", "\n".join(ctx.exception.errors))


if __name__ == "__main__":
    unittest.main()
