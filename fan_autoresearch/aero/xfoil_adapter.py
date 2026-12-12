"""XFOIL-backed implementation of the M2 evaluator protocol."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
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
from .xfoil_lib import XfoilPoint, run_xfoil_lib

DEFAULT_CONDITIONS = Path(__file__).resolve().parents[1] / "configs" / "aero_b0.json"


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
        xfoil_path: str = "libxfoil",
    ):
        self.conditions: AeroConditions = load_aero_conditions(
            conditions_path or DEFAULT_CONDITIONS
        )
        self.runner = runner or run_xfoil_lib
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
