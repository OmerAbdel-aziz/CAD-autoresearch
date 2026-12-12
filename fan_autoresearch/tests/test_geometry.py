import math
import unittest

from fan_autoresearch.cad.blade import (
    Vector3,
    blade_azimuths,
    blade_envelope_radius_mm,
    build_blade_sections,
    build_section,
    interpolate_design_stations,
    min_designed_section_thickness_mm,
    root_tangential_gap_mm,
    section_basis,
    transform_profile_point,
)
from fan_autoresearch.config import load_config
from pathlib import Path

BASELINE = Path(__file__).resolve().parents[1] / "configs" / "baseline_b0.json"


class TestStations(unittest.TestCase):
    def setUp(self):
        self.config = load_config(BASELINE)

    def test_five_design_stations_plus_root_embed(self):
        sections = build_blade_sections(self.config, azimuth_deg=0.0)
        self.assertEqual(len(sections), 6)
        self.assertAlmostEqual(sections[0].station.radius_mm, 5.5)
        self.assertAlmostEqual(sections[-1].station.radius_mm, 18.0)

    def test_interpolated_stations(self):
        result = interpolate_design_stations(self.config, [0.0, 0.25, 0.5, 0.75, 1.0])
        self.assertEqual(len(result), 5)
        self.assertAlmostEqual(result[1].radius_mm, 9.75)
        self.assertAlmostEqual(result[1].chord_mm, 8.125)
        self.assertAlmostEqual(result[1].pitch_deg, 31.25)
        self.assertAlmostEqual(result[3].radius_mm, 15.25)

    def test_section_count_is_consistent(self):
        sections = build_blade_sections(self.config, 0.0)
        counts = {len(section.points) for section in sections}
        self.assertEqual(len(counts), 1)

    def test_section_radial_component_matches_station(self):
        sections = build_blade_sections(self.config, 37.0)
        for section in sections:
            for point in section.points:
                self.assertAlmostEqual(
                    point.dot(section.radial_axis),
                    section.station.radius_mm,
                    places=9,
                )

    def test_chord_length_preserved(self):
        section = build_section(self.config, self.config.tip_station, 0.0)
        # Outline order: TE, upper reversed, LE, lower.  The LE is the point at
        # index n_points - 1, and the distance from the TE is the chord.
        te = section.points[0]
        le = section.points[self.config.airfoil.points_per_surface - 1]
        self.assertAlmostEqual(
            math.dist((te.x, te.y, te.z), (le.x, le.y, le.z)),
            self.config.tip_station.chord_mm,
            places=9,
        )


class TestBasis(unittest.TestCase):
    def test_pitch_zero_uses_tangential_chord(self):
        radial, chord, thickness = section_basis(0.0, 0.0)
        self.assertVectorAlmostEqual(radial, (1.0, 0.0, 0.0))
        self.assertVectorAlmostEqual(chord, (0.0, 1.0, 0.0))
        self.assertVectorAlmostEqual(thickness, (0.0, 0.0, 1.0))

    def test_pitch_ninety_uses_axial_chord(self):
        radial, chord, thickness = section_basis(0.0, 90.0)
        self.assertVectorAlmostEqual(radial, (1.0, 0.0, 0.0))
        self.assertVectorAlmostEqual(chord, (0.0, 0.0, 1.0), places=9)
        self.assertVectorAlmostEqual(thickness, (0.0, -1.0, 0.0), places=9)

    def test_basis_is_orthonormal(self):
        for azimuth in (0.0, 17.0, 72.0, 211.0):
            for pitch in (0.0, 20.0, 35.0, 89.0):
                radial, chord, thickness = section_basis(azimuth, pitch)
                self.assertAlmostEqual(radial.norm(), 1.0)
                self.assertAlmostEqual(chord.norm(), 1.0)
                self.assertAlmostEqual(thickness.norm(), 1.0)
                self.assertAlmostEqual(radial.dot(chord), 0.0, places=12)
                self.assertAlmostEqual(radial.dot(thickness), 0.0, places=12)
                self.assertAlmostEqual(chord.dot(thickness), 0.0, places=12)

    def test_azimuth_rotation(self):
        radial, _, _ = section_basis(90.0, 20.0)
        self.assertVectorAlmostEqual(radial, (0.0, 1.0, 0.0), places=12)

    def test_chord_axis_pitch_components(self):
        _, chord, _ = section_basis(0.0, 35.0)
        self.assertAlmostEqual(chord.x, 0.0, places=12)
        self.assertAlmostEqual(chord.y, math.cos(math.radians(35.0)), places=12)
        self.assertAlmostEqual(chord.z, math.sin(math.radians(35.0)), places=12)

    def assertVectorAlmostEqual(self, vector, expected, places=12):
        self.assertAlmostEqual(vector.x, expected[0], places=places)
        self.assertAlmostEqual(vector.y, expected[1], places=places)
        self.assertAlmostEqual(vector.z, expected[2], places=places)


class TestTransforms(unittest.TestCase):
    def setUp(self):
        self.config = load_config(BASELINE)

    def test_pitch_axis_centering(self):
        # At pitch 0, chordwise offsets are purely tangential.  The outline
        # should span +/- chord/2, with thickness along Z.
        from fan_autoresearch.config import StationConfig

        station = StationConfig(
            fraction=0.0,
            radius_mm=self.config.root_station.radius_mm,
            chord_mm=self.config.root_station.chord_mm,
            pitch_deg=0.0,
        )
        section = build_section(self.config, station, 0.0)
        self.assertAlmostEqual(section.min_tangential_mm, -station.chord_mm / 2.0, places=9)
        self.assertAlmostEqual(section.max_tangential_mm, station.chord_mm / 2.0, places=9)
        thickness_values = [p.z for p in section.points]
        self.assertAlmostEqual(max(thickness_values), section.profile.max_thickness_mm / 2.0, delta=0.4)

    def test_azimuth_rotates_around_z(self):
        station = self.config.tip_station
        a = build_section(self.config, station, 0.0)
        b = build_section(self.config, station, 90.0)
        self.assertAlmostEqual(a.station.radius_mm, b.station.radius_mm)
        self.assertAlmostEqual(a.max_radius_mm, b.max_radius_mm, places=9)
        # Rotating a point by 90 degrees swaps X/Y.
        p = a.points[0]
        q = b.points[0]
        self.assertAlmostEqual(q.x, -p.y, places=9)
        self.assertAlmostEqual(q.y, p.x, places=9)
        self.assertAlmostEqual(q.z, p.z, places=9)

    def test_five_blades_are_evenly_spaced(self):
        azimuths = blade_azimuths(5)
        self.assertEqual(len(azimuths), 5)
        self.assertAlmostEqual(azimuths[0], 0.0)
        self.assertAlmostEqual(azimuths[1], 72.0)
        self.assertAlmostEqual(azimuths[2], 144.0)
        self.assertAlmostEqual(azimuths[3], 216.0)
        self.assertAlmostEqual(azimuths[4], 288.0)

    def test_adjacent_root_sections_have_positive_gap(self):
        gap = root_tangential_gap_mm(self.config)
        self.assertGreater(gap, 0.0)
        self.assertAlmostEqual(gap, 1.3755, delta=0.01)

    def test_envelope_radius_exceeds_station_radius(self):
        radius = blade_envelope_radius_mm(self.config)
        self.assertGreater(radius, 18.0)
        self.assertAlmostEqual(radius, 18.1863, delta=0.01)

    def test_nominal_clearance_and_fit(self):
        envelope = blade_envelope_radius_mm(self.config)
        self.assertAlmostEqual(self.config.nominal_tip_clearance_mm, 1.0)
        self.assertLess(envelope, self.config.duct_radius_mm)
        self.assertGreater(self.config.duct_radius_mm - envelope, 0.8)

    def test_minimum_thickness(self):
        thickness = min_designed_section_thickness_mm(self.config)
        self.assertAlmostEqual(thickness, 0.66, places=12)
        self.assertGreaterEqual(thickness, self.config.validation.min_blade_thickness_mm)

    def test_transform_profile_point_matches_manual_basis(self):
        station = self.config.root_station
        section = build_section(self.config, station, 23.0)
        radial, chord_axis, thickness_axis = section_basis(23.0, station.pitch_deg)
        local = section.profile.outline[10]
        expected = (
            radial.scale(station.radius_mm)
            + chord_axis.scale(local.x - self.config.blade.pitch_axis_fraction * station.chord_mm)
            + thickness_axis.scale(local.y)
        )
        actual = transform_profile_point(
            local,
            radius_mm=station.radius_mm,
            chord_mm=station.chord_mm,
            azimuth_deg=23.0,
            pitch_deg=station.pitch_deg,
            pitch_axis_fraction=self.config.blade.pitch_axis_fraction,
        )
        self.assertAlmostEqual(actual.x, expected.x, places=12)
        self.assertAlmostEqual(actual.y, expected.y, places=12)
        self.assertAlmostEqual(actual.z, expected.z, places=12)


if __name__ == "__main__":
    unittest.main()
