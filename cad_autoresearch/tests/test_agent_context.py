"""Pure tests for M5 history context construction."""

import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.agent.context import build_context, context_to_prompt
from cad_autoresearch.engine.design_space import load_design_space
from cad_autoresearch.engine.store import make_record, register_record

CONFIGS = Path(__file__).resolve().parents[1] / "configs"
SPACE = CONFIGS / "design_space_b0.json"


def record(experiment, decision="valid", metrics=None, failures=None):
    return make_record(
        experiment,
        "C1",
        parent_experiment="B0",
        strategy="ofat",
        hypothesis="test",
        parameter_changes={"airfoil.max_camber": {"from": 0.04, "to": 0.02}},
        authoritative_parameters={"airfoil.max_camber": 0.02},
        configuration={"name": "B0"},
        geometry_hash="sha256:test",
        evaluator={"name": "geometry-only", "version": "0.1.0"},
        validation_status="passed" if decision == "valid" else "failed",
        decision=decision,
        status="failed" if failures else "completed",
        failure_reason=failures,
        metrics=metrics or {},
        artifacts={"preview_png": "/tmp/secret.bin"},
    )


class TestHistoryContext(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        register_record(self.root, record("C1-001", metrics={"cl_max": 0.69}))
        register_record(
            self.root, record("C1-002", "invalid", failures=["geometry failed"])
        )
        self.space = load_design_space(SPACE)

    def tearDown(self):
        self.temp.cleanup()

    def test_context_is_deterministic_and_includes_ids(self):
        a = build_context(self.root, "C1")
        b = build_context(self.root, "C1")

        self.assertEqual(a, b)
        self.assertIn("B0", a.known_experiments)
        self.assertIn("C1-001", a.known_experiments)
        self.assertEqual(len(a.records), 2)

    def test_prompt_includes_bounds_and_measured_values(self):
        prompt = context_to_prompt(build_context(self.root, "C1"), self.space)

        self.assertIn("airfoil.max_camber", prompt)
        self.assertIn("0.02", prompt)
        self.assertIn("cl_max", prompt)
        self.assertIn("geometry failed", prompt)

    def test_prompt_excludes_binary_artifact_paths(self):
        prompt = context_to_prompt(build_context(self.root, "C1"), self.space)

        self.assertNotIn("secret.bin", prompt)


if __name__ == "__main__":
    unittest.main()
