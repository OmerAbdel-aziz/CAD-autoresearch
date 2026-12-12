"""Pure tests for the M6 autonomous campaign loop."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cad_autoresearch.campaign.budgets import load_campaign_config
from cad_autoresearch.campaign.runner import run_autonomous
from cad_autoresearch.config import load_config
from cad_autoresearch.engine.design_space import baseline_point, load_design_space
from cad_autoresearch.engine.evaluator import EvaluationResult
from cad_autoresearch.engine.store import query
from cad_autoresearch.engine.store import experiment_id

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


def settings(path, **overrides):
    data = json.loads((CONFIGS / "campaign_b0.json").read_text(encoding="utf-8"))
    data.update(overrides)
    target = path / "campaign.json"
    target.write_text(json.dumps(data), encoding="utf-8")
    return load_campaign_config(target)


class FakeProposer:
    def __init__(self, value):
        self.value = value
        self.calls = 0

    def __call__(self, context):
        self.calls += 1
        return self.value


class FakeEvaluator:
    name = "openfoam-cfd"
    version = "0.1.0"
    protocol_version = "evaluator-v1"

    def __init__(self, valid=True):
        self.valid = valid
        self.calls = 0

    def evaluate(self, config, artifacts_dir):
        self.calls += 1
        return EvaluationResult(
            "pass" if self.valid else "fail",
            (),
            {"efficiency": 0.4 + 0.01 * self.calls},
            (),
            None if self.valid else ["evaluation failed"],
            {"name": self.name, "version": self.version,
             "protocol_version": self.protocol_version},
        )


class TestAutonomousRunner(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.space = load_design_space(CONFIGS / "design_space_b0.json")
        point = baseline_point(self.space)
        point["airfoil.max_camber"] = 0.02
        self.proposer = FakeProposer(point)
        self.fan_config = load_config(CONFIGS / "baseline_b0.json")

    def tearDown(self):
        self.temp.cleanup()

    def run_campaign(self, config, evaluator, **kwargs):
        with patch("cad_autoresearch.campaign.runner.generate_design") as generator:
            return run_autonomous(
                self.root,
                "A2",
                proposer=self.proposer,
                evaluator=evaluator,
                fan_config=self.fan_config,
                design_space=self.space,
                config=config,
                **kwargs,
            )

    def test_runs_until_experiment_cap_and_records_every_attempt(self):
        config = settings(self.root, max_experiments=3, core_hour_cap=100.0)
        evaluator = FakeEvaluator()

        report = self.run_campaign(config, evaluator)

        self.assertEqual(len(query(self.root)), 3)
        self.assertIn("experiments", report["stop_reasons"])
        self.assertEqual(report["attempts"], 3)
        self.assertEqual(report["best"]["experiment_id"], experiment_id("A2", 3))

    def test_three_invalid_results_stop_the_campaign(self):
        config = settings(self.root, max_experiments=10, core_hour_cap=100.0)
        evaluator = FakeEvaluator(valid=False)

        report = self.run_campaign(config, evaluator)

        self.assertIn("strikes", report["stop_reasons"])
        self.assertEqual(report["attempts"], 3)
        self.assertIsNone(report["best"])

    def test_rerun_is_idempotent_and_force_archives(self):
        config = settings(self.root, max_experiments=2, core_hour_cap=100.0)
        evaluator = FakeEvaluator()

        first = self.run_campaign(config, evaluator)
        self.proposer.calls = 0
        evaluator.calls = 0
        second = self.run_campaign(config, evaluator)

        self.assertEqual(first["attempts"], second["attempts"])
        self.assertEqual(len(query(self.root)), 2)


if __name__ == "__main__":
    unittest.main()
