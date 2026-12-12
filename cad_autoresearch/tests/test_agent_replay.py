"""Pure tests for M5 replay records."""

import json
import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.agent.replay import compare_replay, load_replay, write_replay
from cad_autoresearch.agent.schema import validate_proposal
from cad_autoresearch.engine.design_space import load_design_space

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


def proposal():
    return validate_proposal(
        {
            "campaign_id": "C1",
            "parent_experiment": "B0",
            "parameter_changes": {"airfoil.max_camber": {"from": 0.04, "to": 0.02}},
            "hypothesis": "lower camber reduces drag",
            "expected_effect": "lower drag",
            "evidence": ["B0"],
            "model": "test-model",
            "prompt_sha256": "sha256:prompt",
            "response_sha256": "sha256:response",
        },
        load_design_space(CONFIGS / "design_space_b0.json"),
        {"B0"},
    )


class TestReplay(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_write_and_load_replay_record(self):
        value = proposal()
        path = write_replay(self.root, "C1", value, "prompt text", "response text", {"temperature": 0})

        self.assertTrue(path.is_file())
        record = load_replay(path)
        self.assertEqual(record["proposal"], value)
        self.assertEqual(record["prompt"], "prompt text")
        self.assertEqual(record["settings"], {"temperature": 0})

    def test_compare_replay_detects_matches_and_mismatches(self):
        value = proposal()
        path = write_replay(self.root, "C1", value, "p", "r", {})
        record = load_replay(path)

        self.assertTrue(compare_replay(record, value)["matches"])
        other = proposal()
        object.__setattr__(other, "hypothesis", "different hypothesis")
        self.assertFalse(compare_replay(record, other)["matches"])


if __name__ == "__main__":
    unittest.main()
