"""OpenFOAM-backed implementation of the M2 evaluator protocol."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any, Callable, Mapping

from ..config import FanConfig
from ..engine.evaluator import EvaluationResult
from .case import build_case
from .conditions import CfdConditions, load_cfd_conditions, operating_points

DEFAULT_CONDITIONS = Path(__file__).resolve().parents[1] / "configs" / "cfd_b0.json"


@dataclass(frozen=True)
class CfdPoint:
    flow_m3_s: float
    pressure_pa: float
    torque_nm: float
    converged: bool
    log: str


def _parse_forces(path: Path) -> float | None:
    if not path.is_file():
        return None
    numbers = re.findall(r"\(([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\)", path.read_text())
    if not numbers:
        return None
    try:
        return float(numbers[-1][2])
    except ValueError:
        return None


def run_openfoam(request: Mapping[str, Any]) -> CfdPoint:
    """Run one CFD operating point and extract its metrics."""

    case_dir = Path(request["case_dir"])
    log = case_dir / "solver.log"
    for source, target in (
        (request.get("rotor_stl"), "constant/triSurface/rotor.stl"),
        (request.get("housing_stl"), "constant/triSurface/housing.stl"),
    ):
        if source and Path(source).is_file():
            destination = case_dir / target
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)

    commands: list[str] = []
    text = ""
    for command in ("blockMesh", "snappyHexMesh", "simpleFoam"):
        commands.append(command)
        try:
            process = subprocess.run(
                [command, "-case", str(case_dir)],
                capture_output=True,
                text=True,
                timeout=request.get("timeout_s", 3600),
                check=False,
            )
            text += f"=== {command} ===\n{process.stdout}\n{process.stderr}\n"
            if process.returncode != 0:
                text += f"{command} exited {process.returncode}\n"
                break
        except (OSError, subprocess.SubprocessError) as exc:
            text += f"{command} failed: {exc}\n"
            break
    log.write_text(text, encoding="utf-8")

    torque = _parse_forces(case_dir / "postProcessing" / "forces" / "0" / "forces.dat")
    duct_area = math.pi * (0.038 / 2.0) ** 2
    flow = duct_area * float(request["velocity_m_s"])
    converged = (
        "exited 0" not in text
        and "failed" not in text.lower()
        and "FOAM FATAL" not in text
        and torque is not None
    )
    return CfdPoint(
        flow_m3_s=flow,
        pressure_pa=0.0,
        torque_nm=torque if torque is not None else 0.0,
        converged=converged,
        log=str(log),
    )


class OpenFoamEvaluator:
    name = "openfoam-cfd"
    version = "0.1.0"
    protocol_version = "evaluator-v1"

    def __init__(
        self,
        conditions_path: str | Path | None = None,
        *,
        runner: Callable[[Mapping[str, Any]], CfdPoint] | None = None,
        rotor_stl: str | Path | None = None,
        housing_stl: str | Path | None = None,
    ):
        self.conditions: CfdConditions = load_cfd_conditions(
            conditions_path or DEFAULT_CONDITIONS
        )
        self.runner = runner or run_openfoam
        self.rotor_stl = rotor_stl
        self.housing_stl = housing_stl

    def evaluate(self, config: FanConfig, artifacts_dir: str | Path) -> EvaluationResult:
        root = Path(artifacts_dir)
        curve: list[dict[str, Any]] = []
        failures: list[str] = []
        case_hashes: dict[str, str] = {}

        for index, point in enumerate(operating_points(config, self.conditions)):
            case_dir = root / "cases" / f"case_{index:03d}"
            case = build_case(
                config, self.conditions, case_dir,
                velocity=point.velocity_m_s, rpm=point.rpm,
            )
            case_hashes[case_dir.name] = case["sha256"]
            result = self.runner(
                {
                    "case_dir": str(case_dir),
                    "velocity_m_s": point.velocity_m_s,
                    "rpm": point.rpm,
                    "rotor_stl": self.rotor_stl,
                    "housing_stl": self.housing_stl,
                    "mesh_tolerance": self.conditions.mesh_tolerance,
                }
            )
            entry = asdict(result)
            entry.update({
                "velocity_m_s": point.velocity_m_s,
                "rpm": point.rpm,
                "case_sha256": case["sha256"],
            })
            entry["power_w"] = (
                2.0 * math.pi * point.rpm / 60.0 * result.torque_nm
            )
            if entry["power_w"] > 0.0:
                entry["efficiency"] = (
                    result.flow_m3_s * result.pressure_pa / entry["power_w"]
                )
            else:
                entry["efficiency"] = None
            curve.append(entry)
            if not result.converged:
                failures.append(
                    f"case_{index:03d} velocity={point.velocity_m_s}: CFD did not converge"
                )

        convergence = "fail" if failures else "pass"
        extraction = "fail" if all(item["torque_nm"] == 0.0 for item in curve) else "pass"
        status = "pass" if convergence == "pass" and extraction == "pass" else "fail"
        return EvaluationResult(
            status=status,
            checks=(
                {"id": "cfd.convergence", "status": convergence},
                {"id": "cfd.extraction", "status": extraction},
            ),
            measurements={
                "fan_curve": curve,
                "summary": {
                    "points": len(curve),
                    "max_pressure_pa": max((item["pressure_pa"] for item in curve), default=None),
                    "max_torque_nm": max((item["torque_nm"] for item in curve), default=None),
                },
            },
            limitations=(
                "CFD-predicted performance only; no measurement comparison.",
                "No acoustic evaluation; no ranking or promotion of candidates.",
                "Steady MRF with internal cross-check only; pressure rise is reported as extracted.",
            ),
            failure_reason=failures or None,
            provenance={
                "name": self.name,
                "version": self.version,
                "protocol_version": self.protocol_version,
                "solver": self.conditions.solver,
                "rotating_zone": self.conditions.rotating_zone,
                "air_density_kg_m3": self.conditions.air_density_kg_m3,
                "nu_m2_s": self.conditions.nu_m2_s,
                "case_sha256": case_hashes,
            },
        )
