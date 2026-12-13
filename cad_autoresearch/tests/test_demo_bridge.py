"""Tests for the demo run bridge with a fake runner."""

import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.demo.run_bridge import RunBridge


class TestRunBridge(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_initial_status_is_idle(self):
        bridge = RunBridge(self.root, runner=lambda b: None)
        self.assertEqual(bridge.status()["state"], "idle")

    def test_start_runs_fake_runner_and_records_states(self):
        seen = []

        def fake_runner(bridge):
            seen.append(bridge.status()["state"])
            bridge.set_state("cad")
            seen.append(bridge.status()["state"])
            bridge.set_state("recorded")

        bridge = RunBridge(self.root, runner=fake_runner)
        bridge.start()
        bridge.wait()

        self.assertEqual(bridge.status()["state"], "recorded")
        self.assertEqual(seen, ["proposing", "cad"])
        self.assertEqual(bridge.status()["history"][-1], "recorded")

    def test_failure_is_preserved(self):
        def failing(bridge):
            raise RuntimeError("boom")

        bridge = RunBridge(self.root, runner=failing)
        bridge.start()
        bridge.wait()

        self.assertEqual(bridge.status()["state"], "failed")
        self.assertIn("boom", bridge.status()["error"])


if __name__ == "__main__":
    unittest.main()
