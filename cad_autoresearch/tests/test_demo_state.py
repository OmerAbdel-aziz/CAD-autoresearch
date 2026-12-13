"""Pure tests for M3 demo state built from real M2 records."""

import json
import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.demo.state import build_demo_state, load_demo_config
from cad_autoresearch.engine.store import make_record, register_record

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "demo_b0.json"


def record(experiment="C1-001"):
    return make_record(
        experiment, "C1",
        parent_experiment="B0", strategy="ofat", hypothesis="test",
        parameter_changes={"airfoil.max_camber": {"from": 0.04, "to": 0.02}},
        authoritative_parameters={"airfoil.max_camber": 0.02},
        configuration={"name": "B0"}, geometry_hash="sha256:b7c32e7ede8e",
        evaluator={"name": "geometry-only", "version": "0.1.0",
                   "protocol_version": "evaluator-v1"},
        validation_status="passed", decision="valid", status="completed",
        metrics={"envelope_clearance_mm": 0.8137},
        artifacts={"stl": "exports/C1-001/C1-001.stl",
                   "preview_png": "exports/C1-001/preview.png",
                   "validation_json": "exports/C1-001/validation.json"},
    )


class TestDemoState(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.config = load_demo_config(CONFIG)

    def tearDown(self):
        self.temp.cleanup()

    def test_config_defaults(self):
        self.assertEqual(self.config.experiment_id, "C1-001")
        self.assertEqual(self.config.campaign_id, "C1")
        self.assertEqual(self.config.evaluator, "geometry-only")

    def test_state_uses_real_record_values(self):
        register_record(self.root, record())
        state = build_demo_state(self.root, self.config)

        card = state["card"]
        self.assertEqual(card["experiment_id"], "C1-001")
        self.assertEqual(card["geometry_hash"], "sha256:b7c32e7ede8e")
        self.assertEqual(card["decision"], "valid")
        self.assertEqual(card["evaluator"]["name"], "geometry-only")
        self.assertAlmostEqual(card["metric"]["value"], 0.8137)
        self.assertEqual(card["metric"]["unit"], "mm")
        self.assertEqual(state["viewer"]["stl"], "exports/C1-001/C1-001.stl")

    def test_missing_state_marks_values_as_missing(self):
        state = build_demo_state(self.root, self.config)

        self.assertIsNone(state["card"]["experiment_id"])
        self.assertIn("missing", " ".join(state["limitations"]).lower())


if __name__ == "__main__":
    unittest.main()
