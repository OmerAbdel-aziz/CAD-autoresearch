"""Validation cases for the M4 CFD evaluator."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..config import FanConfig
from ..engine.evaluator import EvaluationResult
from ..evaluation.report import write_json_atomic
from .conditions import CfdConditions


def convergence_check(result: EvaluationResult) -> dict[str, Any]:
    failures = result.failure_reason or []
    return {
        "id": "cfd.convergence",
        "status": "fail" if failures else "pass",
        "expected": "all scheduled CFD points converge",
        "actual": len(failures),
        "message": "unconverged points are preserved in the evaluation result",
    }


def mesh_check(
    result: EvaluationResult, conditions: CfdConditions
) -> dict[str, Any]:
    comparison = (result.measurements or {}).get("mesh_comparison")
    if comparison is None:
        return {
            "id": "cfd.mesh",
            "status": "skip",
            "expected": "coarse/fine agreement within tolerance",
            "actual": None,
            "message": "mesh-independence pair was not run",
        }
    delta = float(comparison.get("relative_delta", 1.0))
    ok = delta <= conditions.mesh_tolerance
    return {
        "id": "cfd.mesh",
        "status": "pass" if ok else "fail",
        "expected": conditions.mesh_tolerance,
        "actual": delta,
        "message": "mesh-independence comparison",
    }


def fan_law_check(
    result: EvaluationResult, conditions: CfdConditions
) -> dict[str, Any]:
    comparison = (result.measurements or {}).get("fan_law")
    if comparison is None:
        return {
            "id": "cfd.fan_law",
            "status": "skip",
            "expected": "off-design speed follows fan laws",
            "actual": None,
            "message": "off-design RPM case was not run",
        }
    error = float(comparison.get("max_error", 1.0))
    ok = error <= conditions.fan_law_tolerance
    return {
        "id": "cfd.fan_law",
        "status": "pass" if ok else "fail",
        "expected": conditions.fan_law_tolerance,
        "actual": error,
        "message": "fan-law cross-check",
    }


def reference_check() -> dict[str, Any]:
    return {
        "id": "cfd.reference",
        "status": "skip",
        "expected": "published or manufacturer fan curve",
        "actual": None,
        "message": "No external fan curve bundled; no external reference tolerance claimed.",
    }


def validate_cfd_result(
    config: FanConfig,
    conditions: CfdConditions,
    result: EvaluationResult,
) -> dict[str, Any]:
    checks = [
        convergence_check(result),
        mesh_check(result, conditions),
        fan_law_check(result, conditions),
        reference_check(),
    ]
    status = "fail" if any(c["status"] == "fail" for c in checks) else "pass"
    limitations = list(result.limitations) + [
        "Mesh independence and fan-law checks are recorded as skipped when not run.",
    ]
    return {"status": status, "checks": checks, "limitations": limitations}


def write_cfd_validation(
    config: FanConfig,
    conditions: CfdConditions,
    result: EvaluationResult,
    output_dir: str | Path,
) -> Path:
    report = validate_cfd_result(config, conditions, result)
    report["evaluator_status"] = result.status
    report["provenance"] = result.provenance
    path = Path(output_dir) / "cfd_validation.json"
    write_json_atomic(path, report)
    return path
