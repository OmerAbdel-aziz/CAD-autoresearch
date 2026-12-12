"""Pure tests for the evaluator interface contract."""

import json
import tempfile
import unittest
from pathlib import Path

from fan_autoresearch.config import load_config
from fan_autoresearch.engine.evaluator import (
    EvaluationError,
    EvaluationResult,
    Evaluator,
    GeometryEvaluator,
)

BASELINE = Path(__file__).resolve().parents[1] / "configs" / "baseline_b0.json"


class FakeEvaluator:
    name = "fake"
    version = "1.0"
    protocol_version = "evaluator-v1"

    def evaluate(self, config, artifacts_dir):
        return EvaluationResult("pass", (), {}, (), None, {"name": "fake"})


def write_validation(directory, *, status, checks=None, measurements=None, limitations=None):
    payload = {
        "status": status,
        "checks": checks if checks is not None else [
            {"id": "geometry.valid", "status": status, "message": "solid validity"}
        ],
        "measurements": measurements if measurements is not None else {"clearance_mm": 0.8},
        "limitations": limitations if limitations is not None else ["geometry-only"],
        "generator": {"name": "fan_autoresearch", "version": "0.1.0", "freecad": "1.1.3"},
    }
    (directory / "validation.json").write_text(json.dumps(payload), encoding="utf-8")
    return payload


class TestEvaluatorContract(unittest.TestCase):
    def test_result_has_required_fields(self):
        result = EvaluationResult("pass", (), {}, (), None, {"name": "fake"})

        self.assertEqual(result.status, "pass")
        self.assertEqual(result.checks, ())
        self.assertEqual(result.measurements, {})
        self.assertEqual(result.limitations, ())
        self.assertIsNone(result.failure_reason)
        self.assertEqual(result.provenance, {"name": "fake"})

    def test_fake_evaluator_satisfies_protocol(self):
        self.assertIsInstance(FakeEvaluator(), Evaluator)


class TestGeometryEvaluator(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.dir = Path(self.temp.name)
        self.config = load_config(BASELINE)
        self.evaluator = GeometryEvaluator()
        write_validation(self.dir, status="pass")

    def tearDown(self):
        self.temp.cleanup()

    def test_adapts_passing_validation_report(self):
        result = self.evaluator.evaluate(self.config, self.dir)

        self.assertEqual(result.status, "pass")
        self.assertIsNone(result.failure_reason)
        self.assertEqual(result.measurements, {"clearance_mm": 0.8})
        self.assertEqual(result.limitations, ("geometry-only",))
        self.assertEqual(result.provenance["name"], "geometry-only")
        self.assertEqual(result.provenance["generator"]["freecad"], "1.1.3")
        self.assertEqual(result.provenance["protocol_version"], "evaluator-v1")

    def test_failed_checks_become_failure_reason(self):
        failed = [{
            "id": "clearance.envelope",
            "status": "fail",
            "message": "rotor touches duct",
        }]
        write_validation(self.dir, status="fail", checks=failed)

        result = self.evaluator.evaluate(self.config, self.dir)

        self.assertEqual(result.status, "fail")
        self.assertEqual(result.failure_reason, ["clearance.envelope: rotor touches duct"])

    def test_missing_report_raises_evaluation_error(self):
        empty = self.dir / "empty"
        empty.mkdir()

        with self.assertRaises(EvaluationError):
            self.evaluator.evaluate(self.config, empty)

    def test_invalid_report_raises_evaluation_error(self):
        (self.dir / "validation.json").write_text("[1, 2, 3]", encoding="utf-8")

        with self.assertRaises(EvaluationError):
            self.evaluator.evaluate(self.config, self.dir)


if __name__ == "__main__":
    unittest.main()
