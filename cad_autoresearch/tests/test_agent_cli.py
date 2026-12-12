"""CLI smoke tests for the M5 agent (no API calls)."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "cad_autoresearch" / "scripts" / "propose.py"


class TestAgentCLI(unittest.TestCase):
    def test_dry_run_emits_proposal_without_network(self):
        with tempfile.TemporaryDirectory() as temporary:
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "--dry-run", "--experiments-dir", temporary],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("proposal", completed.stdout)
        self.assertIn("sha256:", completed.stdout)

    def test_replay_command_reads_record(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            # Create a record using the CLI dry-run itself.
            first = subprocess.run(
                [sys.executable, str(SCRIPT), "--dry-run", "--experiments-dir", str(root)],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(first.returncode, 0, first.stderr)
            records = list((root / "experiments" / "agent" / "C1").glob("*.json"))
            self.assertTrue(records)
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), "--replay", str(records[0])],
                cwd=ROOT,
                capture_output=True,
                text=True,
                check=False,
            )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("matches", completed.stdout)


if __name__ == "__main__":
    unittest.main()
