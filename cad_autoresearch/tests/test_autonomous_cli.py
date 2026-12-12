"""CLI smoke tests for M6 (no API or solver calls)."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "cad_autoresearch" / "scripts" / "run_autonomous.py"


class TestAutonomousCLI(unittest.TestCase):
    def test_dry_run_completes_without_api_or_solver(self):
        with tempfile.TemporaryDirectory() as temporary:
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "--campaign", "A2",
                 "--dry-run", "--experiments-dir", temporary],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("stop_reasons", completed.stdout)
        self.assertIn("attempts", completed.stdout)


if __name__ == "__main__":
    unittest.main()
