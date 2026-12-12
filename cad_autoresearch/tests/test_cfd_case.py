"""Pure tests for OpenFOAM case generation."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.cfd.conditions import load_cfd_conditions
from cad_autoresearch.cfd.case import build_case
from cad_autoresearch.config import load_config

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


class TestCaseGeneration(unittest.TestCase):
    def setUp(self):
        self.config = load_config(CONFIGS / "baseline_b0.json")
        self.conditions = load_cfd_conditions(CONFIGS / "cfd_b0.json")
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_writes_complete_case_tree(self):
        case = build_case(self.config, self.conditions, self.root / "case")

        for name in (
            "blockMeshDict", "snappyHexMeshDict", "MRFProperties",
            "transportProperties", "turbulenceProperties",
            "controlDict", "fvSchemes", "fvSolution",
        ):
            self.assertTrue(Path(case["files"][name]).is_file(), name)
        for name in ("U", "p", "k", "omega"):
            self.assertTrue(Path(case["files"][name]).is_file(), name)

    def test_case_is_deterministic(self):
        a = build_case(self.config, self.conditions, self.root / "first")
        b = build_case(self.config, self.conditions, self.root / "second")

        self.assertEqual(a["sha256"], b["sha256"])

    def test_dry_run_cli_emits_case_hashes(self):
        root = Path(__file__).resolve().parents[2]
        completed = subprocess.run(
            [
                sys.executable,
                str(root / "cad_autoresearch" / "scripts" / "run_cfd.py"),
                "--dry-run",
                "--output-dir", str(self.root / "cli"),
            ],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("sha256:", completed.stdout)

    def test_case_contains_mrf_and_solver_settings(self):
        case = build_case(self.config, self.conditions, self.root / "case")
        text = Path(case["files"]["MRFProperties"]).read_text(encoding="utf-8")

        self.assertIn("MRF", text)
        self.assertIn("rotorZone", text)
        control = Path(case["files"]["controlDict"]).read_text(encoding="utf-8")
        self.assertIn("simpleFoam", control)
        self.assertIn("forces", control)


if __name__ == "__main__":
    unittest.main()
