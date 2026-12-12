"""Pure tests for the LLM proposal schema and guardrails."""

import copy
import json
import unittest
from pathlib import Path

from cad_autoresearch.agent.schema import (
    ProposalError,
    load_agent_config,
    proposal_to_dict,
    validate_proposal,
)
from cad_autoresearch.engine.design_space import load_design_space

CONFIGS = Path(__file__).resolve().parents[1] / "configs"
SPACE = CONFIGS / "design_space_b0.json"


def payload():
    return {
        "campaign_id": "C1",
        "parent_experiment": "C1-001",
        "parameter_changes": {"airfoil.max_camber": {"from": 0.04, "to": 0.02}},
        "hypothesis": "Lower camber may reduce drag",
        "expected_effect": "lower drag, possibly lower lift",
        "evidence": ["C1-001", "C1-002"],
        "model": "opencode-model",
        "prompt_sha256": "sha256:prompt",
        "response_sha256": "sha256:response",
    }


class TestAgentConfig(unittest.TestCase):
    def test_config_defaults(self):
        config = load_agent_config(CONFIGS / "agent_b0.json")

        self.assertEqual(config.provider, "opencode")
        self.assertAlmostEqual(config.temperature, 0.0)
        self.assertEqual(config.token_cap, 100000)


class TestProposalValidation(unittest.TestCase):
    def setUp(self):
        self.space = load_design_space(SPACE)
        self.known = {"C1-001", "C1-002"}

    def test_valid_proposal_is_accepted(self):
        proposal = validate_proposal(payload(), self.space, self.known)

        self.assertEqual(proposal.parent_experiment, "C1-001")
        self.assertEqual(proposal.evidence, ("C1-001", "C1-002"))
        self.assertEqual(proposal_to_dict(proposal), payload() | {
            "evidence": ["C1-001", "C1-002"]
        })

    def test_out_of_bounds_value_is_rejected(self):
        data = payload()
        data["parameter_changes"]["airfoil.max_camber"]["to"] = 0.99

        with self.assertRaises(ProposalError):
            validate_proposal(data, self.space, self.known)

    def test_unknown_parameter_is_rejected(self):
        data = payload()
        data["parameter_changes"] = {"not.a.parameter": {"from": 1, "to": 2}}

        with self.assertRaises(ProposalError):
            validate_proposal(data, self.space, self.known)

    def test_missing_evidence_is_rejected(self):
        data = payload()
        data["evidence"] = ["C1-999"]

        with self.assertRaises(ProposalError):
            validate_proposal(data, self.space, self.known)

    def test_model_supplied_decision_is_rejected(self):
        data = payload()
        data["decision"] = "valid"

        with self.assertRaises(ProposalError):
            validate_proposal(data, self.space, self.known)


if __name__ == "__main__":
    unittest.main()
