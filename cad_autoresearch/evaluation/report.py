"""Validation report and experiment-record persistence.

All records are JSON.  Writes are atomic so an interrupted run cannot leave a
half-written report that looks valid.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
import platform
from pathlib import Path
import subprocess
import tempfile
from typing import Any

from cad_autoresearch import GENERATOR_NAME, HASH_NAMESPACE, __version__
from cad_autoresearch.config import FanConfig, config_to_dict


@dataclass
class Check:
    check_id: str
    category: str
    status: str
    expected: Any = None
    actual: Any = None
    unit: str = ""
    message: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.check_id,
            "category": self.category,
            "status": self.status,
            "expected": self.expected,
            "actual": self.actual,
            "unit": self.unit,
            "message": self.message,
        }


@dataclass
class ValidationReport:
    experiment_id: str
    generated_at: str
    generator: dict[str, Any]
    parameters: dict[str, Any]
    checks: list[Check] = field(default_factory=list)
    measurements: dict[str, Any] = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)
    artifacts: dict[str, str] = field(default_factory=dict)

    def add(
        self,
        check_id: str,
        category: str,
        status: str,
        *,
        expected: Any = None,
        actual: Any = None,
        unit: str = "",
        message: str = "",
    ) -> None:
        if status not in {"pass", "fail", "skip"}:
            raise ValueError(f"invalid check status: {status}")
        self.checks.append(
            Check(check_id, category, status, expected, actual, unit, message)
        )

    @property
    def summary(self) -> dict[str, int]:
        counts = {"pass": 0, "fail": 0, "skip": 0}
        for check in self.checks:
            counts[check.status] += 1
        return counts

    @property
    def status(self) -> str:
        return "fail" if self.summary["fail"] else "pass"

    @property
    def failure_reason(self) -> list[str] | None:
        failures = [
            f"{check.check_id}: {check.message or 'failed'}"
            for check in self.checks
            if check.status == "fail"
        ]
        return failures or None

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0",
            "experiment_id": self.experiment_id,
            "generated_at": self.generated_at,
            "generator": self.generator,
            "parameters": self.parameters,
            "summary": self.summary,
            "status": self.status,
            "checks": [check.to_dict() for check in self.checks],
            "measurements": self.measurements,
            "limitations": self.limitations,
            "artifacts": self.artifacts,
        }

    def write(self, path: str | Path) -> Path:
        path = Path(path)
        write_json_atomic(path, self.to_dict())
        return path


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def generator_metadata() -> dict[str, Any]:
    return {
        "name": GENERATOR_NAME,
        "version": __version__,
        "git_commit": git_commit(),
        "freecad": freecad_runtime_version(),
        "python": platform.python_version(),
        "platform": platform.platform(),
    }


def git_commit() -> str | None:
    repo_root = Path(__file__).resolve().parents[2]
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    value = result.stdout.strip()
    return value or None


def freecad_runtime_version() -> str | None:
    try:
        import FreeCAD  # type: ignore

        version = FreeCAD.Version()
        return ".".join(str(part) for part in version[:3])
    except Exception:
        return None


def geometry_hash(config: FanConfig) -> str:
    payload = {
        "generator": HASH_NAMESPACE,
        "generator_version": __version__,
        "configuration": config_to_dict(config),
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def make_experiment_record(
    config: FanConfig,
    report: ValidationReport,
    *,
    hypothesis: str,
    parent_experiment: str | None,
    parameter_changes: dict[str, Any],
    strategy: str,
    decision: str,
    artifacts: dict[str, str],
    created_at: str | None = None,
) -> dict[str, Any]:
    passed = report.status == "pass"
    return {
        "experiment_schema_version": "1.0",
        "experiment_id": config.name,
        "parent_experiment": parent_experiment,
        "hypothesis": hypothesis,
        "parameters": config_to_dict(config),
        "parameter_changes": parameter_changes,
        "strategy": strategy,
        "created_at": created_at or utc_now_iso(),
        "evaluation_protocol_version": "geometry-only-v1",
        "generator": report.generator,
        "geometry_hash": geometry_hash(config),
        "solver": {
            "name": "geometry-only",
            "version": "0.1.0",
            "configuration": {
                "policy": "validity_and_clearance_only",
                "checks": sorted(
                    {
                        check.check_id
                        for check in report.checks
                        if check.category in {"geometry", "clearance", "export"}
                    }
                ),
            },
        },
        "validation_status": "passed" if passed else "failed",
        "metrics": report.measurements,
        "decision": decision if passed else "failed",
        "failure_reason": report.failure_reason,
        "artifacts": artifacts,
        "execution": {
            "python": platform.python_version(),
            "freecad": freecad_runtime_version(),
            "platform": platform.platform(),
        },
    }


def write_json_atomic(path: str | Path, data: Any) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise
    return path
