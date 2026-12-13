"""Tests for the M7 production dashboard and review CLI (no CAD export)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cad_autoresearch.review.final_dashboard import create_final_app

ROOT = Path(__file__).resolve().parents[2]


class TestFinalDashboard(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "final").mkdir(parents=True, exist_ok=True)
        (self.root / "final" / "report.json").write_text(
            json.dumps({"campaign_id": "A2", "limitations": ["2D/3D only"]}),
            encoding="utf-8",
        )
        (self.root / "final" / "approval.json").write_text(
            json.dumps({"decision": "approved", "candidate": "A2-001"}),
            encoding="utf-8",
        )
        self.client = TestClient(create_final_app(self.root))

    def tearDown(self):
        self.temp.cleanup()

    def test_report_endpoint(self):
        response = self.client.get("/api/report")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["campaign_id"], "A2")

    def test_approval_endpoint(self):
        response = self.client.get("/api/approval")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["decision"], "approved")

    def test_main_page_is_served(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("CAD-autoresearch", response.text)

    def test_finalize_review_dry_run(self):
        completed = subprocess.run(
            [sys.executable, str(ROOT / "cad_autoresearch" / "scripts" / "finalize_review.py"),
             "--dry-run"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("limitations", completed.stdout)


if __name__ == "__main__":
    unittest.main()
