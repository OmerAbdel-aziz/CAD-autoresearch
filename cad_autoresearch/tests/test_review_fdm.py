"""Pure tests for M7 FDM printability screening."""

import unittest
from pathlib import Path

from cad_autoresearch.config import load_config
from cad_autoresearch.review.fdm import screen_fdm

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "baseline_b0.json"


class TestFdmScreening(unittest.TestCase):
    def setUp(self):
        self.config = load_config(CONFIG)

    def test_thin_tip_section_is_reported_not_fixed(self):
        before = self.config.airfoil.max_thickness
        report = screen_fdm(
            self.config, {"min_measured_section_thickness_mm": 0.6592}
        )

        check = next(c for c in report["checks"] if c["id"] == "fdm.tip_thickness")
        self.assertEqual(check["status"], "fail")
        self.assertAlmostEqual(check["actual"], 0.6592)
        self.assertEqual(self.config.airfoil.max_thickness, before)

    def test_acceptable_thickness_passes(self):
        report = screen_fdm(
            self.config, {"min_measured_section_thickness_mm": 1.2}
        )

        check = next(c for c in report["checks"] if c["id"] == "fdm.tip_thickness")
        self.assertEqual(check["status"], "pass")

    def test_root_embed_and_clearance_checks_exist(self):
        report = screen_fdm(self.config, {"envelope_clearance_mm": 0.8137})

        ids = {c["id"] for c in report["checks"]}
        self.assertIn("fdm.root_embed", ids)
        self.assertIn("fdm.clearance", ids)

    def test_limitations_deny_strength_claims(self):
        report = screen_fdm(self.config, {})

        self.assertTrue(any("no fea" in item.lower() for item in report["limitations"]))
        self.assertTrue(any("strength" in item.lower() for item in report["limitations"]))


if __name__ == "__main__":
    unittest.main()
