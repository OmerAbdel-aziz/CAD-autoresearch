"""FastAPI facade tests for the demo frontend (no CAD/API calls)."""

import threading
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from cad_autoresearch.demo.api import create_app
from cad_autoresearch.demo.state import load_demo_config
from cad_autoresearch.engine.store import make_record, register_record

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


class FakeBridge:
    def __init__(self):
        self.started = threading.Event()

    def start(self):
        self.started.set()

    def status(self):
        return {"state": "idle"}


class TestDemoAPI(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "exports" / "C1-001").mkdir(parents=True)
        (self.root / "exports" / "C1-001" / "C1-001.stl").write_bytes(b"solid fake\nendsolid fake\n")
        register_record(
            self.root,
            make_record(
                "C1-001", "C1", parent_experiment="B0", strategy="ofat",
                hypothesis="test", parameter_changes={},
                authoritative_parameters={}, configuration={},
                geometry_hash="sha256:test", evaluator={"name": "geometry-only"},
                validation_status="passed", decision="valid", status="completed",
                metrics={"envelope_clearance_mm": 0.81},
                artifacts={"stl": "exports/C1-001/C1-001.stl"},
            ),
        )
        self.bridge = FakeBridge()
        self.config = load_demo_config(CONFIGS / "demo_b0.json")
        self.client = TestClient(create_app(self.root, self.config, self.bridge))

    def tearDown(self):
        self.temp.cleanup()

    def test_state_endpoint(self):
        response = self.client.get("/api/demo/state")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["card"]["experiment_id"], "C1-001")

    def test_status_endpoint(self):
        self.assertEqual(self.client.get("/api/demo/status").json(), {"state": "idle"})

    def test_file_endpoint(self):
        response = self.client.get("/api/demo/files/C1-001/C1-001.stl")
        self.assertEqual(response.status_code, 200)
        self.assertIn("solid fake", response.text)

    def test_run_endpoint_starts_bridge(self):
        response = self.client.post("/api/demo/run")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(self.bridge.started.wait(2))

    def test_both_surfaces_are_served(self):
        landing = self.client.get("/")
        dashboard = self.client.get("/dashboard")
        self.assertEqual(landing.status_code, 200)
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn("engineering system", landing.text)
        self.assertIn("importmap", dashboard.text)
        self.assertIn("three.module.js", dashboard.text)

    def test_viewer_assets_are_vendored(self):
        static = Path(__file__).resolve().parents[1] / "demo" / "static"
        for name in ("three.module.js", "STLLoader.js", "OrbitControls.js"):
            self.assertTrue((static / "vendor" / name).is_file(), name)
        script = (static / "dashboard.js").read_text(encoding="utf-8")
        self.assertIn("STLLoader", script)
        self.assertIn("OrbitControls", script)
        self.assertIn("wireframe", script)


if __name__ == "__main__":
    unittest.main()
