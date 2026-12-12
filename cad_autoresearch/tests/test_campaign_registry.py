"""Pure tests for the M6 best-candidate registry."""

import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.campaign.registry import (
    Registry,
    load_registry,
    update_registry,
    write_registry,
)


def record(experiment, decision="valid", metric=0.5):
    return {
        "experiment_id": experiment,
        "decision": decision,
        "geometry_hash": f"sha256:{experiment}",
        "metrics": {"efficiency": metric},
    }


class TestRegistry(unittest.TestCase):
    def test_valid_candidate_becomes_best(self):
        registry = Registry(campaign_id="A2", metric_name="efficiency")

        updated = update_registry(registry, record("A2-001"))

        self.assertEqual(updated.best.experiment_id, "A2-001")
        self.assertEqual(updated.history, ("A2-001",))

    def test_invalid_candidate_is_ignored(self):
        registry = Registry(campaign_id="A2", metric_name="efficiency")

        updated = update_registry(registry, record("A2-001", "invalid", 9.0))

        self.assertIsNone(updated.best)
        self.assertEqual(updated.history, ())

    def test_only_improving_valid_candidate_replaces_best(self):
        registry = update_registry(
            Registry(campaign_id="A2", metric_name="efficiency"),
            record("A2-001", metric=0.6),
        )

        lower = update_registry(registry, record("A2-002", metric=0.3))
        higher = update_registry(registry, record("A2-003", metric=0.8))

        self.assertEqual(lower.best.experiment_id, "A2-001")
        self.assertEqual(higher.best.experiment_id, "A2-003")

    def test_geometry_only_records_first_valid_with_limitation(self):
        updated = update_registry(
            Registry(campaign_id="A2", metric_name=None), record("A2-001")
        )

        self.assertEqual(updated.best.experiment_id, "A2-001")
        self.assertTrue(any("ranking" in item.lower() for item in updated.limitations))

    def test_write_and_load_registry(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            registry = update_registry(
                Registry(campaign_id="A2", metric_name="efficiency"), record("A2-001")
            )
            path = write_registry(root, registry)

            self.assertEqual(load_registry(path), registry)


if __name__ == "__main__":
    unittest.main()
