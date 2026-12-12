"""Pure tests for M6 budget accounting and stop rules."""

import unittest
from pathlib import Path

from cad_autoresearch.campaign.budgets import (
    BudgetState,
    load_campaign_config,
    record_attempt,
    should_stop,
)

CONFIG = Path(__file__).resolve().parents[1] / "configs" / "campaign_b0.json"


class TestBudgets(unittest.TestCase):
    def setUp(self):
        self.config = load_campaign_config(CONFIG)

    def test_defaults(self):
        self.assertEqual(self.config.max_experiments, 10)
        self.assertAlmostEqual(self.config.core_hour_cap, 4.0)
        self.assertEqual(self.config.strike_limit, 3)

    def test_initial_state_does_not_stop(self):
        self.assertFalse(should_stop(self.config, BudgetState())["stop"])

    def test_experiment_cap_stops(self):
        state = BudgetState(experiments_run=10, core_hours=0.1)
        result = should_stop(self.config, state)

        self.assertTrue(result["stop"])
        self.assertIn("experiments", result["reasons"])

    def test_core_hour_cap_stops(self):
        state = BudgetState(experiments_run=1, core_hours=4.0)
        result = should_stop(self.config, state)

        self.assertTrue(result["stop"])
        self.assertIn("core_hours", result["reasons"])

    def test_three_strikes_stop(self):
        self.assertFalse(should_stop(self.config, BudgetState(strikes=2))["stop"])
        self.assertTrue(should_stop(self.config, BudgetState(strikes=3))["stop"])

    def test_attempt_updates_state_and_improvement_resets_strikes(self):
        state = BudgetState(strikes=2)
        next_state = record_attempt(
            self.config, state, evaluator="openfoam-cfd", improving=True
        )

        self.assertEqual(next_state.experiments_run, 1)
        self.assertAlmostEqual(next_state.core_hours, 4.0)
        self.assertEqual(next_state.strikes, 0)
        self.assertEqual(state.strikes, 2)
