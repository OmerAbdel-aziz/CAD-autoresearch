"""Real libxfoil smoke test; skipped when the library is unavailable."""

import tempfile
import unittest
from pathlib import Path

from fan_autoresearch.aero.conditions import load_aero_conditions
from fan_autoresearch.aero.coordinates import write_station_coordinates
from fan_autoresearch.aero.xfoil_lib import run_xfoil_lib
from fan_autoresearch.config import load_config

try:
    from fan_autoresearch.aero.xfoil_lib import library_path

    library_path()
    HAS_LIB = True
except (FileNotFoundError, OSError):
    HAS_LIB = False

ROOT = Path(__file__).resolve().parents[2]
CONFIGS = ROOT / "fan_autoresearch" / "configs"


@unittest.skipUnless(HAS_LIB, "libxfoil is unavailable in this environment")
class TestRealXfoil(unittest.TestCase):
    def test_single_point_runs_and_returns_finite_coefficients(self):
        config = load_config(CONFIGS / "baseline_b0.json")
        conditions = load_aero_conditions(CONFIGS / "aero_b0.json")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            written = write_station_coordinates(config, conditions, root)
            point = run_xfoil_lib(
                {
                    "station": "s00",
                    "dat_path": str(written["paths"]["s00"]),
                    "re": 1.0e5,
                    "mach": 0.05,
                    "ncrit": 9.0,
                    "max_iterations": 200,
                    "aoa_deg": 5.0,
                    "output_dir": str(root / "xfoil"),
                }
            )

            self.assertTrue((root / "xfoil" / Path(point.log).name).is_file())
            self.assertLess(abs(point.cl), 100.0)
            self.assertLess(abs(point.cd), 100.0)
            self.assertTrue(point.converged)


if __name__ == "__main__":
    unittest.main()
