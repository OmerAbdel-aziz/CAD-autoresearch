"""Real OpenFOAM smoke test; skipped when the solver is unavailable."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from cad_autoresearch.cfd.case import build_case
from cad_autoresearch.cfd.conditions import load_cfd_conditions, parse_cfd_conditions
from cad_autoresearch.cfd.openfoam_adapter import run_openfoam
from cad_autoresearch.config import load_config

HAS_OPENFOAM = all(
    shutil.which(name) for name in ("blockMesh", "snappyHexMesh", "simpleFoam")
)
CONFIGS = Path(__file__).resolve().parents[1] / "configs"


def write_cube(path: Path, center: tuple[float, float, float], size: float) -> None:
    x, y, z = center
    h = size / 2.0
    vertices = [
        (x - h, y - h, z - h), (x + h, y - h, z - h),
        (x + h, y + h, z - h), (x - h, y + h, z - h),
        (x - h, y - h, z + h), (x + h, y - h, z + h),
        (x + h, y + h, z + h), (x - h, y + h, z + h),
    ]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
        (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    lines = ["solid surface"]
    for a, b, c, d in faces:
        for p, q, r in ((a, b, c), (a, c, d)):
            lines.append("  facet normal 0 0 0")
            lines.append("    outer loop")
            for index in (p, q, r):
                lines.append(f"      vertex {vertices[index][0]} {vertices[index][1]} {vertices[index][2]}")
            lines.append("    endloop")
            lines.append("  endfacet")
    lines.append("endsolid surface")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@unittest.skipUnless(HAS_OPENFOAM, "OpenFOAM is unavailable in this environment")
class TestRealOpenFOAM(unittest.TestCase):
    def test_case_runs_and_preserves_logs(self):
        config = load_config(CONFIGS / "baseline_b0.json")
        data = json.loads((CONFIGS / "cfd_b0.json").read_text(encoding="utf-8"))
        data["solver"]["max_iterations"] = 5
        data["operating"]["inlet_velocities_m_s"] = [0.5]

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            conditions_path = root / "cfd.json"
            conditions_path.write_text(json.dumps(data), encoding="utf-8")
            conditions = parse_cfd_conditions(data)
            case_dir = root / "case"
            build_case(config, conditions, case_dir)
            rotor = root / "rotor.stl"
            housing = root / "housing.stl"
            write_cube(rotor, (0.0, 0.0, 0.01), 0.02)
            write_cube(housing, (0.0, 0.0, 0.0), 0.10)

            point = run_openfoam(
                {
                    "case_dir": str(case_dir),
                    "velocity_m_s": 0.5,
                    "rpm": 5000.0,
                    "rotor_stl": str(rotor),
                    "housing_stl": str(housing),
                    "timeout_s": 120,
                }
            )

            log = Path(point.log)
            self.assertTrue(log.is_file())
            text = log.read_text(encoding="utf-8")
            self.assertIn("=== blockMesh ===", text)
            self.assertIn("=== simpleFoam ===", text)


if __name__ == "__main__":
    unittest.main()
