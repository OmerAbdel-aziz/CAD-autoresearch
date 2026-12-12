import math
import unittest

from fan_autoresearch.cad.airfoil import (
    AirfoilProfile,
    camber_line,
    cosine_spacing,
    generate_naca_profile,
    generate_parametric_profile,
    parse_designation,
    thickness_distribution,
)


class TestNacaDesignation(unittest.TestCase):
    def test_4412_parameters(self):
        self.assertEqual(parse_designation("4412"), (0.04, 0.40, 0.12))

    def test_symmetric_0012(self):
        self.assertEqual(parse_designation("0012"), (0.0, 0.0, 0.12))

    def test_rejects_bad_designation(self):
        for bad in ("", "441", "44120", "44a2", "0412"):
            with self.assertRaises(ValueError):
                parse_designation(bad)


class TestNaca4412(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = generate_naca_profile("4412", chord_mm=100.0, n_points=201)

    def test_returns_profile(self):
        self.assertIsInstance(self.profile, AirfoilProfile)

    def test_max_camber_near_four_percent(self):
        self.assertAlmostEqual(self.profile.max_camber_mm / 100.0, 0.04, delta=2e-4)

    def test_max_thickness_near_twelve_percent(self):
        self.assertAlmostEqual(self.profile.max_thickness_mm / 100.0, 0.12, delta=2e-4)

    def test_leading_edge_at_origin(self):
        le = self.profile.leading_edge
        self.assertAlmostEqual(le.x, 0.0, places=12)
        self.assertAlmostEqual(le.y, 0.0, places=12)

    def test_closed_trailing_edge(self):
        upper = self.profile.trailing_edge_upper
        lower = self.profile.trailing_edge_lower
        self.assertAlmostEqual(upper.x, lower.x, places=9)
        self.assertAlmostEqual(upper.y, lower.y, places=9)
        self.assertAlmostEqual(upper.x, 100.0, places=9)
        self.assertAlmostEqual(upper.y, 0.0, places=9)

    def test_outline_is_closed_and_valid(self):
        outline = self.profile.outline
        self.assertEqual(len(outline), 2 * len(self.profile.upper) - 2)
        self.assertFalse(_same(outline[0], outline[-1]))
        for point in outline:
            self.assertTrue(math.isfinite(point.x))
            self.assertTrue(math.isfinite(point.y))
            self.assertGreaterEqual(point.x, -1e-12)
            self.assertLessEqual(point.x, 100.0 + 1e-12)
        for a, b in zip(outline, outline[1:]):
            self.assertFalse(_same(a, b))

    def test_upper_and_lower_ordering(self):
        upper_x = [p.x for p in self.profile.upper]
        lower_x = [p.x for p in self.profile.lower]
        self.assertEqual(upper_x, sorted(upper_x))
        self.assertEqual(lower_x, sorted(lower_x))


class TestSymmetricAirfoil(unittest.TestCase):
    def test_0012_is_symmetric(self):
        profile = generate_naca_profile("0012", chord_mm=50.0, n_points=101)
        self.assertAlmostEqual(profile.max_camber_mm, 0.0, places=10)
        for upper, lower in zip(profile.upper, profile.lower):
            self.assertAlmostEqual(upper.x, lower.x, places=10)
            self.assertAlmostEqual(upper.y, -lower.y, places=10)
        self.assertAlmostEqual(profile.max_thickness_mm / 50.0, 0.12, delta=2e-4)

    def test_2412_camber(self):
        profile = generate_naca_profile("2412", chord_mm=100.0, n_points=201)
        self.assertAlmostEqual(profile.max_camber_mm / 100.0, 0.02, delta=2e-4)


class TestCosineSpacing(unittest.TestCase):
    def test_endpoints_and_clustering(self):
        xs = cosine_spacing(81)
        self.assertEqual(len(xs), 81)
        self.assertEqual(xs[0], 0.0)
        self.assertEqual(xs[-1], 1.0)
        self.assertLess(xs[1], 0.001)
        self.assertGreater(xs[-2], 0.999)
        self.assertTrue(all(a < b for a, b in zip(xs, xs[1:])))

    def test_rejects_too_few_points(self):
        with self.assertRaises(ValueError):
            cosine_spacing(2)


class TestEquationHelpers(unittest.TestCase):
    def test_thickness_zero_at_leading_edge(self):
        self.assertEqual(thickness_distribution(0.0, 0.12), 0.0)

    def test_closed_thickness_zero_at_trailing_edge(self):
        self.assertAlmostEqual(thickness_distribution(1.0, 0.12, True), 0.0, places=12)

    def test_open_thickness_positive_at_trailing_edge(self):
        self.assertGreater(thickness_distribution(1.0, 0.12, False), 0.0)

    def test_camber_peak_at_position(self):
        yc, dyc = camber_line(0.4, 0.04, 0.4)
        self.assertAlmostEqual(yc, 0.04, places=12)
        self.assertAlmostEqual(dyc, 0.0, places=12)

    def test_symmetric_camber_zero(self):
        self.assertEqual(camber_line(0.3, 0.0, 0.0), (0.0, 0.0))


class TestParametricAirfoil(unittest.TestCase):
    def test_reproduces_legacy_naca_4412_profile_exactly(self):
        legacy = generate_naca_profile("4412", chord_mm=100.0, n_points=81)

        parametric = generate_parametric_profile(
            0.04, 0.40, 0.12, chord_mm=100.0, n_points=81, designation="4412"
        )

        self.assertEqual(parametric, legacy)

    def test_continuous_parameters_are_honored(self):
        profile = generate_parametric_profile(
            0.045, 0.42, 0.13, chord_mm=100.0, n_points=201,
            designation="m4.50-p42.0-t13.00",
        )

        self.assertAlmostEqual(profile.max_camber_mm / 100.0, 0.045, delta=2e-4)
        # Measured vertical thickness is slightly below design thickness for a
        # cambered section because the surfaces are offset normal to the camber
        # line; 5e-4 is a documented sampling/measurement tolerance.
        self.assertAlmostEqual(profile.max_thickness_mm / 100.0, 0.13, delta=5e-4)
        self.assertEqual(profile.designation, "m4.50-p42.0-t13.00")

    def test_rejects_non_finite_or_out_of_range_parameters(self):
        for args in (
            (-0.01, 0.4, 0.12),
            (0.04, -0.1, 0.12),
            (0.04, 1.1, 0.12),
            (0.04, 0.4, 0.0),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                generate_parametric_profile(*args, chord_mm=100.0)


class TestScalingAndDeterminism(unittest.TestCase):
    def test_chord_scaling(self):
        small = generate_naca_profile("4412", 10.0, 61)
        large = generate_naca_profile("4412", 20.0, 61)
        for a, b in zip(small.outline, large.outline):
            self.assertAlmostEqual(a.x * 2.0, b.x, places=10)
            self.assertAlmostEqual(a.y * 2.0, b.y, places=10)

    def test_deterministic(self):
        a = generate_naca_profile("4412", 9.0, 81)
        b = generate_naca_profile("4412", 9.0, 81)
        self.assertEqual(a, b)

    def test_open_trailing_edge_outline(self):
        profile = generate_naca_profile("4412", 100.0, 81, close_trailing_edge=False)
        self.assertEqual(len(profile.outline), 2 * len(profile.upper) - 1)
        self.assertNotAlmostEqual(
            profile.trailing_edge_upper.y,
            profile.trailing_edge_lower.y,
            places=6,
        )


def _same(a, b, tolerance=1e-12):
    return abs(a.x - b.x) <= tolerance and abs(a.y - b.y) <= tolerance


if __name__ == "__main__":
    unittest.main()
