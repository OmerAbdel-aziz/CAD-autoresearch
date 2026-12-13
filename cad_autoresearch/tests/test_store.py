"""Pure tests for the file-based experiment store."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cad_autoresearch.engine.store import (
    archive_campaign,
    experiment_id,
    load_index,
    make_record,
    query,
    read_record,
    register_campaign,
    register_record,
    resume,
)


def sample_record(
    experiment="C1-001", status="completed", decision="valid",
    hash_="sha256:aaa", campaign="C1",
):
    return make_record(
        experiment,
        campaign,
        parent_experiment="B0",
        strategy="ofat",
        hypothesis="OFAT: airfoil.max_camber from 0.04 to 0.02 (low bound)",
        parameter_changes={
            "airfoil.max_camber": {"from": 0.04, "to": 0.02}
        },
        authoritative_parameters={"airfoil.max_camber": 0.02},
        configuration={"name": "B0", "airfoil": {"max_camber": 0.02}},
        geometry_hash=hash_,
        evaluator={"name": "geometry-only", "version": "0.1.0"},
        validation_status="passed",
        decision=decision,
        status=status,
        metrics={"envelope_clearance_mm": 0.8},
        checks=[{"id": "geometry.valid", "status": "pass"}],
        limitations=["geometry-only"],
        failure_reason=None,
        artifacts={"validation_json": "exports/C1-001/validation.json"},
        created_at="2026-12-12T00:00:00+00:00",
        completed_at="2026-12-12T00:00:01+00:00",
    )


class TestRecordSchema(unittest.TestCase):
    def test_record_contains_all_v2_fields(self):
        record = sample_record()

        self.assertEqual(record["experiment_schema_version"], "2.0")
        self.assertEqual(record["experiment_id"], "C1-001")
        self.assertEqual(record["campaign_id"], "C1")
        self.assertEqual(record["status"], "completed")
        for field in (
            "parent_experiment", "strategy", "hypothesis", "parameter_changes",
            "authoritative_parameters", "configuration", "geometry_hash",
            "evaluator", "validation_status", "decision", "failure_reason",
            "metrics", "checks", "limitations", "artifacts", "created_at",
            "completed_at",
        ):
            self.assertIn(field, record)


class TestStorePersistence(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_register_and_read_record_round_trip(self):
        record = sample_record()

        path = register_record(self.root, record)

        self.assertTrue(path.is_file())
        self.assertEqual(read_record(self.root, "C1", "C1-001"), record)

    def test_index_is_written_and_contains_record_summary(self):
        register_record(self.root, sample_record())

        index = load_index(self.root)
        self.assertEqual(index["experiments"]["C1-001"]["decision"], "valid")
        self.assertEqual(index["experiments"]["C1-001"]["geometry_hash"], "sha256:aaa")

    def test_baseline_record_is_not_touched(self):
        baseline = self.root / "B0" / "experiment.json"
        baseline.parent.mkdir(parents=True)
        baseline.write_text('{"experiment_id": "B0"}', encoding="utf-8")
        original = baseline.read_text(encoding="utf-8")

        register_record(self.root, sample_record())

        self.assertEqual(baseline.read_text(encoding="utf-8"), original)

    def test_atomic_write_cleans_temp_file_on_failure(self):
        with patch("cad_autoresearch.evaluation.report.os.replace", side_effect=OSError("boom")):
            with self.assertRaises(OSError):
                register_record(self.root, sample_record())

        leftovers = list(self.root.rglob("*.tmp"))
        self.assertEqual(leftovers, [])


class TestQueryResumeAndArchive(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        register_campaign(self.root, "C1", ["C1-001", "C1-002", "C1-003"], "ofat")

    def tearDown(self):
        self.temp.cleanup()

    def test_ids_are_deterministic(self):
        self.assertEqual(experiment_id("C1", 1), "C1-001")
        self.assertEqual(experiment_id("C1", 12), "C1-012")
        self.assertEqual(experiment_id("C9", 7), "C9-007")

    def test_query_finds_nested_experiments_directory(self):
        register_record(
            self.root / "experiments",
            sample_record("C9-001", campaign="C9"),
        )

        found = query(self.root, campaign_id="C9")

        self.assertEqual([r["experiment_id"] for r in found], ["C9-001"])

    def test_query_filters_by_campaign_and_status(self):
        register_record(self.root, sample_record("C1-001", "completed", "valid"))
        register_record(self.root, sample_record("C1-002", "failed", "invalid", "sha256:bbb"))
        register_record(self.root, sample_record("C2-001", "completed", "valid", "sha256:ccc", campaign="C2"))

        c1 = query(self.root, campaign_id="C1")
        self.assertEqual([r["experiment_id"] for r in c1], ["C1-001", "C1-002"])
        failed = query(self.root, status="failed")
        self.assertEqual([r["experiment_id"] for r in failed], ["C1-002"])

    def test_resume_returns_only_planned_ids_without_records(self):
        register_record(self.root, sample_record("C1-001", "completed", "valid"))
        register_record(self.root, sample_record("C1-002", "failed", "invalid", "sha256:bbb"))

        self.assertEqual(resume(self.root, "C1"), ["C1-003"])

    def test_archive_renames_campaign_without_deleting_records(self):
        register_record(self.root, sample_record("C1-001"))
        target = self.root / "C1"

        archived = archive_campaign(self.root, "C1")

        self.assertFalse(target.exists())
        self.assertTrue(archived.is_dir())
        self.assertTrue((archived / "C1-001" / "experiment.json").is_file())
        self.assertTrue(archived.name.startswith("C1.backup."))
        self.assertEqual(query(self.root), [])
        with self.assertRaises(FileNotFoundError):
            read_record(self.root, archived.name, "C1-001")

    def test_second_rerun_creates_no_duplicate_records(self):
        record = sample_record("C1-001")
        register_record(self.root, record)
        register_record(self.root, record)

        records = query(self.root)
        self.assertEqual([r["experiment_id"] for r in records], ["C1-001"])
        self.assertEqual(load_index(self.root)["experiments"]["C1-001"]["decision"], "valid")


if __name__ == "__main__":
    unittest.main()
