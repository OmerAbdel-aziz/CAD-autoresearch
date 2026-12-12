"""Evaluator interface contract and the M2 geometry adapter.

M3/M4 evaluators must be able to implement :class:`Evaluator` without changing
the campaign runner.  The evaluator grades a candidate; it never proposes one.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Mapping, Protocol, runtime_checkable

from ..config import FanConfig


class EvaluationError(RuntimeError):
    """Raised when an evaluator cannot produce a result."""


@dataclass(frozen=True)
class EvaluationResult:
    status: str  # "pass" | "fail"
    checks: tuple[dict[str, Any], ...]
    measurements: dict[str, Any]
    limitations: tuple[str, ...]
    failure_reason: list[str] | None
    provenance: dict[str, Any]


@runtime_checkable
class Evaluator(Protocol):
    name: str
    version: str
    protocol_version: str

    def evaluate(self, config: FanConfig, artifacts_dir: str | Path) -> EvaluationResult:
        ...


class GeometryEvaluator:
    """Adapt the existing geometry validation report to the evaluator protocol."""

    name = "geometry-only"
    version = "0.1.0"
    protocol_version = "evaluator-v1"

    def evaluate(self, config: FanConfig, artifacts_dir: str | Path) -> EvaluationResult:
        path = Path(artifacts_dir) / "validation.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise EvaluationError(f"cannot read validation report {path}: {exc}") from exc
        if not isinstance(data, Mapping):
            raise EvaluationError(f"validation report must be a JSON object: {path}")

        status = data.get("status")
        if status not in {"pass", "fail"}:
            raise EvaluationError(f"validation report has invalid status: {status!r}")

        checks = tuple(data.get("checks", []))
        failures = [
            f"{check.get('id', 'unknown')}: {check.get('message') or 'failed'}"
            for check in checks
            if check.get("status") == "fail"
        ]
        if status == "fail" and not failures:
            failures = ["validation: failed"]

        provenance = {
            "name": self.name,
            "version": self.version,
            "protocol_version": self.protocol_version,
            "generator": dict(data.get("generator", {})),
            "settings": {"validation_report": str(path), "status": status},
        }
        return EvaluationResult(
            status=status,
            checks=checks,
            measurements=dict(data.get("measurements", {})),
            limitations=tuple(data.get("limitations", [])),
            failure_reason=failures or None,
            provenance=provenance,
        )
