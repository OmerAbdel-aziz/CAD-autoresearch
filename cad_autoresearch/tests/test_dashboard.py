"""Tests for the local dashboard prototype API bridge."""

import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from cad_autoresearch.engine.store import make_record, register_campaign, register_record

try:
    from fastapi.testclient import TestClient

    from cad_autoresearch.dashboard.server import create_app

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False


def record(experiment="C1-001", status="completed", decision="valid", artifacts=None):
    return make_record(
        experiment,
        "C1",
        parent_experiment="B0",
        strategy="ofat",
        hypothesis="OFAT test",
        parameter_changes={"airfoil.max_camber": {"from": 0.04, "to": 0.02}},
        authoritative_parameters={"airfoil.max_camber": 0.02},
        configuration={"name": "B0"},
        geometry_hash="sha256:aaa",
        evaluator={"name": "xfoil-2d", "version": "0.1.0"},
        metrics={"stations": {"s00": {"summary": {"cl_max": 0.692}}}},
        validation_status="passed" if decision == "valid" else "failed",
        decision=decision,
        status=status,
        artifacts=artifacts or {"validation_json": "/tmp/validation.json"},
    )


@unittest.skipUnless(HAS_FASTAPI, "FastAPI is unavailable in this environment")
class TestDashboardBridge(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.experiments = self.root / "experiments"
        self.exports = self.root / "exports"
        self.client = TestClient(
            create_app(experiments_dir=self.experiments, exports_dir=self.exports)
        )

    def tearDown(self):
        self.temp.cleanup()

    def register_with_files(self, experiment="C1-001"):
        directory = self.exports / experiment
        directory.mkdir(parents=True, exist_ok=True)
        preview = directory / "preview.png"
        preview.write_bytes(b"\x89PNG\r\n\x1a\n" + b"fake preview bytes")
        step = directory / f"{experiment}.step"
        step.write_text("ISO-10303-21; fake STEP", encoding="utf-8")
        fcstd = directory / f"{experiment}.FCStd"
        fcstd.write_bytes(b"PK\x03\x04 fake FCStd")
        register_record(
            self.experiments,
            record(
                experiment,
                artifacts={
                    "preview_png": str(preview),
                    "step": str(step),
                    "fcstd": str(fcstd),
                },
            ),
        )

    def test_serves_preview_image(self):
        self.register_with_files()

        response = self.client.get("/api/files/C1/C1-001/preview_png")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "image/png")
        self.assertTrue(response.content.startswith(b"\x89PNG"))

    def test_serves_step_as_download(self):
        self.register_with_files()

        response = self.client.get("/api/files/C1/C1-001/step")

        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response.headers["content-disposition"])
        self.assertIn("C1-001.step", response.headers["content-disposition"])

    def test_unknown_artifact_is_404(self):
        self.register_with_files()

        self.assertEqual(
            self.client.get("/api/files/C1/C1-001/unknown").status_code, 404
        )

    def test_lists_campaigns_from_index(self):
        register_campaign(self.experiments, "C1", ["C1-001"], "ofat")

        response = self.client.get("/api/campaigns")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()[0]["campaign_id"], "C1")

    def test_lists_experiments_with_filters(self):
        register_record(self.experiments, record("C1-001"))
        register_record(self.experiments, record("C1-002", "failed", "invalid"))

        all_records = self.client.get("/api/experiments").json()
        failed = self.client.get("/api/experiments", params={"status": "failed"}).json()

        self.assertEqual(len(all_records), 2)
        self.assertEqual([r["experiment_id"] for r in failed], ["C1-002"])

    def test_gets_one_experiment(self):
        register_record(self.experiments, record())

        response = self.client.get("/api/experiments/C1/C1-001")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["decision"], "valid")

    def test_gets_artifact_paths(self):
        register_record(self.experiments, record())

        response = self.client.get("/api/artifacts/C1/C1-001")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["artifacts"]["validation_json"], "/tmp/validation.json"
        )

    def test_index_page_is_served(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("CAD-autoresearch", response.text)
        self.assertIn("Run campaign", response.text)
        self.assertIn("Evaluator", response.text)
        self.assertIn("CL max", response.text)
        self.assertIn("Preview", response.text)

    def test_static_ui_files_exist_and_call_api(self):
        static = Path(__file__).resolve().parents[1] / "dashboard" / "static"

        self.assertTrue((static / "index.html").is_file())
        script = (static / "app.js").read_text(encoding="utf-8")
        self.assertIn("/api/campaigns", script)
        self.assertIn("/api/experiments", script)
        self.assertIn("/api/files/", script)
        self.assertIn("preview_png", script)
        self.assertIn("clMax", script)
        self.assertIn("record.evaluator", script)
        self.assertIn("/run", script)
        served = self.client.get("/static/app.js")
        self.assertEqual(served.status_code, 200)
        self.assertIn("getJSON", served.text)

    def test_run_endpoint_preserves_campaign_evaluator(self):
        register_campaign(
            self.experiments, "C1", ["C1-001"], "ofat", evaluator="xfoil-2d"
        )
        started = threading.Event()

        def fake_run(*args, **kwargs):
            started.set()

        with patch("cad_autoresearch.dashboard.server.run_campaign", side_effect=fake_run) as runner:
            response = self.client.post(
                "/api/campaigns/C1/run", json={"max_experiments": 2}
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "started")
        self.assertTrue(started.wait(2))
        self.assertEqual(runner.call_args.kwargs["evaluator_name"], "xfoil-2d")

    def test_relative_artifact_path_is_resolved_against_exports(self):
        directory = self.exports / "C1-001"
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "preview.png").write_bytes(b"\x89PNG fake")
        register_record(
            self.experiments,
            record(
                artifacts={"preview_png": "C1-001/preview.png"}
            ),
        )

        response = self.client.get("/api/files/C1/C1-001/preview_png")

        self.assertEqual(response.status_code, 200)
