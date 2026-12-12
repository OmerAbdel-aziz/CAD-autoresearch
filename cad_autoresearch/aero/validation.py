"""Validation cases for the M3 aerodynamic evaluator."""

from __future__ import annotations

from pathlib import Path
import tempfile
from typing import Any, Callable, Mapping

from ..cad.airfoil import generate_parametric_profile
from ..config import FanConfig
from ..engine.evaluator import EvaluationResult
from ..evaluation.report import write_json_atomic
from .xfoil_lib import XfoilPoint, run_xfoil_lib


def geometry_check(config: FanConfig) -> dict[str, Any]:
    """Check generated coordinates reproduce the configured airfoil parameters."""

    profile = generate_parametric_profile(
        config.airfoil.max_camber,
        config.airfoil.camber_position,
        config.airfoil.max_thickness,
        1.0,
        n_points=config.airfoil.points_per_surface,
        close_trailing_edge=config.airfoil.close_trailing_edge,
        designation="geometry-check",
    )
    camber_error = abs(profile.max_camber_mm - config.airfoil.max_camber)
    thickness_error = abs(profile.max_thickness_mm - config.airfoil.max_thickness)
    ok = camber_error <= 2e-3 and thickness_error <= 2e-3
    return {
        "id": "aero.geometry",
        "status": "pass" if ok else "fail",
        "expected": {
            "max_camber": config.airfoil.max_camber,
            "max_thickness": config.airfoil.max_thickness,
        },
        "actual": {"max_camber": profile.max_camber_mm,
                   "max_thickness": profile.max_thickness_mm},
        "message": "generated coordinates reproduce configured airfoil parameters",
    }


def symmetry_check(
    runner: Callable[[Mapping[str, Any]], XfoilPoint] | None = None
) -> dict[str, Any]:
    """NACA 0012 at alpha 0 must have near-zero lift."""

    runner = runner or run_xfoil_lib
    with tempfile.TemporaryDirectory(prefix="fan_symmetry_") as temporary:
        output = Path(temporary)
        profile = generate_parametric_profile(
            0.0, 0.0, 0.12, 1.0, n_points=81, designation="0012"
        )
        points = list(reversed(profile.upper)) + list(profile.lower[1:])
        path = output / "symmetric.dat"
        path.write_text(
            "\n".join(["0012"] + [f"{p.x:.12g} {p.y:.12g}" for p in points]) + "\n",
            encoding="utf-8",
        )
        point = runner(
            {
                "station": "symmetric",
                "dat_path": str(path),
                "re": 1.0e5,
                "mach": 0.05,
                "ncrit": 9.0,
                "max_iterations": 200,
                "aoa_deg": 0.0,
                "output_dir": str(output / "xfoil"),
            }
        )
    ok = point.converged and abs(point.cl) <= 0.02
    return {
        "id": "aero.symmetry",
        "status": "pass" if ok else "fail",
        "expected": "CL ~ 0 for NACA 0012 at alpha 0",
        "actual": point.cl,
        "message": "symmetric section has near-zero lift",
    }


def convergence_check(result: EvaluationResult) -> dict[str, Any]:
    failures = result.failure_reason or []
    return {
        "id": "aero.convergence",
        "status": "fail" if failures else "pass",
        "expected": "all requested XFOIL points converge",
        "actual": len(failures),
        "message": "unconverged points are preserved in the evaluation result",
    }


def reference_check() -> dict[str, Any]:
    return {
        "id": "aero.reference",
        "status": "skip",
        "expected": "published low-Re NACA 4412 polar",
        "actual": None,
        "message": "No trusted low-Re reference polar is bundled; no numeric tolerance claimed.",
    }


def validate_aero_result(
    config: FanConfig,
    result: EvaluationResult,
    *,
    runner: Callable[[Mapping[str, Any]], XfoilPoint] | None = None,
) -> dict[str, Any]:
    checks = [
        geometry_check(config),
        symmetry_check(runner),
        convergence_check(result),
        reference_check(),
    ]
    status = "fail" if any(c["status"] == "fail" for c in checks) else "pass"
    limitations = list(result.limitations) + [
        "No trusted low-Re reference polar bundled; no numeric reference tolerance claimed."
    ]
    return {"status": status, "checks": checks, "limitations": limitations}


def write_aero_validation(
    config: FanConfig,
    result: EvaluationResult,
    output_dir: str | Path,
    *,
    runner: Callable[[Mapping[str, Any]], XfoilPoint] | None = None,
) -> Path:
    report = validate_aero_result(config, result, runner=runner)
    report["evaluator_status"] = result.status
    report["provenance"] = result.provenance
    path = Path(output_dir) / "aero_validation.json"
    write_json_atomic(path, report)
    return path
