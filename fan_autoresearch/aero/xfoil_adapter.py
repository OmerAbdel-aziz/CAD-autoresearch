"""XFOIL-backed implementation of the M2 evaluator protocol."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import re
import subprocess
from typing import Any, Callable, Mapping

from ..config import FanConfig
from ..engine.evaluator import EvaluationResult
from .conditions import (
    AeroConditions,
    aoa_sweep,
    load_aero_conditions,
    station_conditions,
)
from .coordinates import station_key, write_station_coordinates

DEFAULT_CONDITIONS = Path(__file__).resolve().parents[1] / "configs" / "aero_b0.json"


@dataclass(frozen=True)
class XfoilPoint:
    cl: float
    cd: float
    cm: float
    converged: bool
    log: str


def run_xfoil_batch(request: Mapping[str, Any]) -> XfoilPoint:
    """Run one XFOIL batch case and parse its coefficients from stdout."""

    output = Path(request["output_dir"])
    output.mkdir(parents=True, exist_ok=True)
    name = f"{request['station']}_a{float(request['aoa_deg']):+06.2f}".replace(".", "p")
    deck = output / f"{name}.inp"
    log = output / f"{name}.log"
    commands = [
        f"LOAD {request['dat_path']}",
        "OPER",
        f"VISC {request['re']:.6g}",
        f"MACH {request['mach']:.6g}",
        f"ITER {request['max_iterations']}",
        f"VPAR N {request['ncrit']:.6g}",
        f"ALFA {request['aoa_deg']:.6g}",
        "QUIT",
    ]
    deck.write_text("\n".join(commands) + "\n", encoding="utf-8")
    try:
        process = subprocess.run(
            [request.get("xfoil_path", "xfoil")],
            input="\n".join(commands) + "\n",
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        text = process.stdout + "\n" + process.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        text = f"XFOIL execution failed: {exc}"
    log.write_text(text, encoding="utf-8")

    cl = _coefficient(text, "CL")
    cd = _coefficient(text, "CD")
    cm = _coefficient(text, "CM")
    converged = (
        None not in (cl, cd, cm)
        and "not converged" not in text.lower()
        and "failed to converge" not in text.lower()
    )
    return XfoilPoint(
        cl=cl if cl is not None else 0.0,
        cd=cd if cd is not None else 0.0,
        cm=cm if cm is not None else 0.0,
        converged=converged,
        log=str(log),
    )


def _coefficient(text: str, name: str) -> float | None:
    match = re.search(rf"\b{name}\s*=\s*([-+0-9.eE]+)", text)
    return float(match.group(1)) if match else None


class XfoilEvaluator:
    """Evaluate 2D airfoil sections using XFOIL batch mode."""

    name = "xfoil-2d"
    version = "0.1.0"
    protocol_version = "evaluator-v1"

    def __init__(
        self,
        conditions_path: str | Path | None = None,
        *,
        runner: Callable[[Mapping[str, Any]], XfoilPoint] | None = None,
        xfoil_path: str = "xfoil",
    ):
        self.conditions: AeroConditions = load_aero_conditions(
            conditions_path or DEFAULT_CONDITIONS
        )
        self.runner = runner or run_xfoil_batch
        self.xfoil_path = xfoil_path

    def evaluate(self, config: FanConfig, artifacts_dir: str | Path) -> EvaluationResult:
        root = Path(artifacts_dir)
        written = write_station_coordinates(config, self.conditions, root)
        xfoil_dir = root / "xfoil"
        angles = aoa_sweep(self.conditions)
        stations: dict[str, Any] = {}
        failures: list[str] = []

        for index, station in enumerate(station_conditions(config, self.conditions)):
            key = station_key(index)
            polars: list[dict[str, Any]] = []
            for angle in angles:
                point = self.runner(
                    {
                        "station": key,
                        "dat_path": str(written["paths"][key]),
                        "re": station.re,
                        "aoa_deg": angle,
                        "ncrit": self.conditions.ncrit,
                        "mach": self.conditions.mach_max,
                        "max_iterations": self.conditions.max_iterations,
                        "output_dir": str(xfoil_dir),
                        "xfoil_path": self.xfoil_path,
                    }
                )
                value = asdict(point)
                value["aoa_deg"] = angle
                polars.append(value)
                if not point.converged:
                    failures.append(f"{key} alpha={angle}: XFOIL did not converge")
            converged = [item["cl"] for item in polars if item["converged"]]
            stations[key] = {
                "re": station.re,
                "chord_mm": station.chord_mm,
                "radius_mm": station.radius_mm,
                "sha256": written["stations"][key]["sha256"],
                "polars": polars,
                "summary": {
                    "cl_max": max(converged) if converged else None,
                    "stall_angle_deg": next(
                        (item["aoa_deg"] for item in polars if not item["converged"]), None
                    ),
                    "cd_min": min((item["cd"] for item in polars), default=None),
                },
            }

        total = len(stations) * len(angles)
        coordinate_check = "pass" if all(path.is_file() for path in written["paths"].values()) else "fail"
        convergence_check = "pass" if not failures else "fail"
        status = "pass" if coordinate_check == "pass" and convergence_check == "pass" else "fail"
        if coordinate_check == "fail":
            failures.insert(0, "coordinates: station .dat files missing")

        return EvaluationResult(
            status=status,
            checks=(
                {"id": "aero.coordinates", "status": coordinate_check},
                {"id": "aero.convergence", "status": convergence_check},
            ),
            measurements={
                "stations": stations,
                "summary": {
                    "total_points": total,
                    "converged_points": total - len(failures),
                },
            },
            limitations=(
                "2D section analysis only; no full-fan performance claim.",
                "Angle of attack is an independent sweep, not mapped from blade pitch.",
                "Low Reynolds number regime: results are method-dependent.",
            ),
            failure_reason=failures or None,
            provenance={
                "name": self.name,
                "version": self.version,
                "protocol_version": self.protocol_version,
                "xfoil_path": self.xfoil_path,
                "settings": {
                    "nu_m2_s": self.conditions.nu_m2_s,
                    "aoa_min_deg": self.conditions.aoa_min_deg,
                    "aoa_max_deg": self.conditions.aoa_max_deg,
                    "aoa_step_deg": self.conditions.aoa_step_deg,
                    "ncrit": self.conditions.ncrit,
                    "mach_max": self.conditions.mach_max,
                    "max_iterations": self.conditions.max_iterations,
                },
                "station_sha256": {
                    key: station["sha256"] for key, station in stations.items()
                },
            },
        )
