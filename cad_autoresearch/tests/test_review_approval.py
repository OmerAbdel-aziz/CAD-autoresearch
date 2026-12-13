"""Pure tests for the M7 human approval gate."""

import json
import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.campaign.registry import BestCandidate, Registry
from cad_autoresearch.review.approval import ApprovalError, approve

REGISTRY = Registry(
    campaign_id="A2", metric_name="efficiency",
    best=BestCandidate("A2-001", "sha256:candidate", "efficiency", 0.42),
    history=("A2-001",),
)


class TestApproval(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_valid_approval_is_recorded(self):
        record = approve(
            self.root, "omer", "A2-001", "CFD metrics acceptable", REGISTRY
        )

        path = self.root / "final" / "approval.json"
        self.assertTrue(path.is_file())
        written = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(written, record)
        self.assertEqual(record["geometry_hash"], "sha256:candidate")
        self.assertEqual(record["decision"], "approved")

    def test_empty_reviewer_or_rationale_rejected(self):
        for reviewer, rationale in (("", "ok"), ("omer", "")):
            with self.subTest(reviewer=reviewer), self.assertRaises(ApprovalError):
                approve(self.root, reviewer, "A2-001", rationale, REGISTRY)

    def test_candidate_must_be_registry_best(self):
        with self.assertRaises(ApprovalError):
            approve(self.root, "omer", "A2-999", "ok", REGISTRY)

    def test_duplicate_approval_requires_supersede(self):
        approve(self.root, "omer", "A2-001", "first", REGISTRY)

        with self.assertRaises(ApprovalError):
            approve(self.root, "omer", "A2-001", "again", REGISTRY)
        record = approve(
            self.root, "omer", "A2-001", "again", REGISTRY, supersede=True
        )
        self.assertEqual(record["supersedes"], "sha256:candidate")


if __name__ == "__main__":
    unittest.main()
