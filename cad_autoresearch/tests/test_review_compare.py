"""Pure tests for the M7 baseline-vs-optimized report."""

import json
import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.campaign.registry import BestCandidate, Registry
from cad_autoresearch.review.compare import build_comparison, load_review_config
from cad_autoresearch.engine.store import make_record, register_record

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "review_b0.json"


class TestComparison(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        baseline = self.root / "experiments" / "B0" / "experiment.json"
        baseline.parent.mkdir(parents=True, exist_ok=True)
        baseline.write_text(json.dumps({
            "experiment_id": "B0",
            "decision": "baseline",
            "geometry_hash": "sha256:baseline",
            "parameters": {"name": "B0"},
            "metrics": {"envelope_clearance_mm": 0.8137},
        }), encoding="utf-8")
        register_record(self.root, make_record(
            "A2-001", "A2",
            parent_experiment="B0", strategy="agent", hypothesis="test",
            parameter_changes={"airfoil.max_camber": {"from": 0.04, "to": 0.02}},
            authoritative_parameters={"airfoil.max_camber": 0.02},
            configuration={"name": "A2-001"}, geometry_hash="sha256:candidate",
            evaluator={"name": "openfoam-cfd", "version": "0.1.0"},
            validation_status="passed", decision="valid", status="completed",
            metrics={"efficiency": 0.42},
            artifacts={},
        ))
        self.config = load_review_config(CONFIG)

    def tearDown(self):
        self.temp.cleanup()

    def test_report_compares_baseline_and_best(self):
        registry = Registry(
            campaign_id="A2", metric_name="efficiency",
            best=BestCandidate("A2-001", "sha256:candidate", "efficiency", 0.42),
            history=("A2-001",),
        )

        report = build_comparison("B0", registry, self.root, self.config)

        self.assertEqual(report["baseline"]["experiment_id"], "B0")
        self.assertEqual(report["optimized"]["experiment_id"], "A2-001")
        self.assertAlmostEqual(report["optimized"]["metrics"]["efficiency"], 0.42)
        self.assertEqual(report["campaign_id"], "A2")

    def test_missing_metrics_are_explicit(self):
        registry = Registry(
            campaign_id="A2", metric_name="efficiency",
            best=BestCandidate("A2-001", "sha256:candidate", "efficiency", None),
            history=("A2-001",),
        )

        report = build_comparison("B0", registry, self.root, self.config)

        self.assertIn("missing", report["limitations"][0].lower())

    def test_geometry_only_states_no_ranking(self):
        registry = Registry(
            campaign_id="A2", metric_name=None,
            best=BestCandidate("A2-001", "sha256:candidate", None, None),
            history=("A2-001",),
            limitations=("No performance ranking was possible.",),
        )

        report = build_comparison("B0", registry, self.root, self.config)

        self.assertTrue(any("ranking" in item.lower() for item in report["limitations"]))


if __name__ == "__main__":
    unittest.main()
