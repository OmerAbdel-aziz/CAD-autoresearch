"""Pure tests for XFOIL station coordinate generation."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cad_autoresearch.aero.conditions import load_aero_conditions, station_conditions
from cad_autoresearch.aero.coordinates import write_station_coordinates
from cad_autoresearch.config import load_config

ROOT = Path(__file__).resolve().parents[2]
CONFIGS = ROOT / "cad_autoresearch" / "configs"
FAN_PATH = CONFIGS / "baseline_b0.json"
AERO_PATH = CONFIGS / "aero_b0.json"


class TestStationCoordinates(unittest.TestCase):
    def setUp(self):
        self.config = load_config(FAN_PATH)
        self.conditions = load_aero_conditions(AERO_PATH)
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_writes_five_deterministic_coordinate_files(self):
        first = self.root / "first"
        second = self.root / "second"

        a = write_station_coordinates(self.config, self.conditions, first)
        b = write_station_coordinates(self.config, self.conditions, second)

        self.assertEqual(len(a["paths"]), 5)
        self.assertEqual(set(a["paths"]), set(b["paths"]))
        for key in a["paths"]:
            self.assertTrue(a["paths"][key].is_file())
            self.assertEqual(
                hashlib.sha256(a["paths"][key].read_bytes()).hexdigest(),
                hashlib.sha256(b["paths"][key].read_bytes()).hexdigest(),
            )

    def test_coordinate_file_shape_and_endpoints(self):
        written = write_station_coordinates(self.config, self.conditions, self.root)
        path = written["paths"]["s00"]
        lines = path.read_text(encoding="utf-8").strip().splitlines()

        self.assertTrue(lines[0].startswith("B0"))
        points = [tuple(map(float, line.split())) for line in lines[1:]]
        self.assertEqual(len(points), 2 * self.config.airfoil.points_per_surface - 1)
        self.assertAlmostEqual(points[0][0], 1.0)
        self.assertAlmostEqual(points[-1][0], 1.0)
        self.assertAlmostEqual(max(point[0] for point in points), 1.0, places=9)

    def test_summary_records_reynolds_and_hashes(self):
        summary = write_station_coordinates(self.config, self.conditions, self.root)

        stations = station_conditions(self.config, self.conditions)
        self.assertAlmostEqual(summary["stations"]["s00"]["re"], stations[0].re)
        self.assertTrue(summary["stations"]["s00"]["sha256"].startswith("sha256:"))

    def test_dry_run_cli_emits_conditions_without_xfoil(self):
        completed = subprocess.run(
            [
                sys.executable,
                str(ROOT / "cad_autoresearch" / "scripts" / "run_aero.py"),
                "--dry-run",
                "--output-dir", str(self.root / "cli"),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("aoa", completed.stdout)
        self.assertIn("sha256:", completed.stdout)
        self.assertTrue((self.root / "cli" / "summary.json").is_file())


class TestRunAeroEvaluation(unittest.TestCase):
    def test_real_mode_writes_evaluation_result(self):
        from cad_autoresearch.engine.evaluator import EvaluationResult
        from cad_autoresearch.scripts.run_aero import main

        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)
            result = EvaluationResult(
                "pass", (), {"stations": {}}, (), None, {"name": "xfoil-2d"}
            )
            with patch("cad_autoresearch.scripts.run_aero.XfoilEvaluator") as evaluator:
                evaluator.return_value.evaluate.return_value = result
                code = main(["--output-dir", str(output)])

            self.assertEqual(code, 0)
            written = json.loads((output / "aero_result.json").read_text(encoding="utf-8"))
            self.assertEqual(written["status"], "pass")
            self.assertEqual(written["provenance"]["name"], "xfoil-2d")
            self.assertTrue((output / "aero_validation.json").is_file())


if __name__ == "__main__":
    unittest.main()
