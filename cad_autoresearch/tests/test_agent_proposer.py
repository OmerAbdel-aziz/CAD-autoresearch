"""Pure tests for the M5 proposer and guardrails."""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.agent.proposer import Proposer
from cad_autoresearch.agent.schema import ProposalError
from cad_autoresearch.engine.design_space import load_design_space

CONFIGS = Path(__file__).resolve().parents[1] / "configs"


class FakeResponder:
    def __init__(self, payload):
        self.payload = payload
        self.prompts = []

    def __call__(self, prompt, config):
        self.prompts.append(prompt)
        return json.dumps(self.payload)


class TestProposer(unittest.TestCase):
    def setUp(self):
        self.space = load_design_space(CONFIGS / "design_space_b0.json")
        self.context = type(
            "Context",
            (),
            {
                "campaign_id": "C1",
                "records": (),
                "known_experiments": frozenset({"B0", "C1-001"}),
            },
        )()
        self.payload = {
            "campaign_id": "C1",
            "parent_experiment": "C1-001",
            "parameter_changes": {"airfoil.max_camber": {"from": 0.04, "to": 0.02}},
            "hypothesis": "lower camber reduces drag",
            "expected_effect": "lower drag",
            "evidence": ["C1-001"],
        }

    def proposer(self, responder):
        return Proposer(self.space, responder=responder, model="test-model")

    def test_returns_valid_proposal_with_hashes(self):
        responder = FakeResponder(self.payload)
        proposal = self.proposer(responder).propose(self.context)

        self.assertEqual(proposal.model, "test-model")
        self.assertEqual(
            proposal.prompt_sha256,
            "sha256:" + hashlib.sha256(responder.prompts[0].encode()).hexdigest(),
        )
        self.assertIn("airfoil.max_camber", responder.prompts[0])

    def test_out_of_bounds_response_is_rejected(self):
        payload = json.loads(json.dumps(self.payload))
        payload["parameter_changes"]["airfoil.max_camber"]["to"] = 9.0

        with self.assertRaises(ProposalError):
            self.proposer(FakeResponder(payload)).propose(self.context)

    def test_model_supplied_decision_is_rejected(self):
        payload = json.loads(json.dumps(self.payload))
        payload["decision"] = "valid"

        with self.assertRaises(ProposalError):
            self.proposer(FakeResponder(payload)).propose(self.context)

    def test_invalid_json_is_rejected(self):
        class BadResponder:
            def __call__(self, prompt, config):
                return "not json"

        with self.assertRaises(ProposalError):
            self.proposer(BadResponder()).propose(self.context)


if __name__ == "__main__":
    unittest.main()
