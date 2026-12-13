"""Baseline-vs-optimized comparison for the final report."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Mapping

from ..campaign.registry import Registry
from ..engine.store import query


@dataclass(frozen=True)
class ReviewConfig:
    schema_version: str
    baseline_id: str
    final_export_formats: tuple[str, ...]
    nozzle_mm: float
    layer_height_mm: float
    min_wall_mm: float


def load_review_config(path: str | Path) -> ReviewConfig:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    fdm = payload.get("fdm") or {}
    return ReviewConfig(
        schema_version=payload.get("schema_version", ""),
        baseline_id=payload.get("baseline_id", "B0"),
        final_export_formats=tuple(payload.get("final_export_formats", ())),
        nozzle_mm=float(fdm.get("nozzle_mm", 0.4)),
        layer_height_mm=float(fdm.get("layer_height_mm", 0.2)),
        min_wall_mm=float(fdm.get("min_wall_mm", 0.8)),
    )


def _baseline(root: Path, baseline_id: str) -> dict[str, Any]:
    try:
        record = json.loads(
            (root / "experiments" / baseline_id / "experiment.json").read_text(encoding="utf-8")
        )
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return {
            "experiment_id": baseline_id,
            "geometry_hash": None,
            "parameters": {},
            "metrics": {},
        }
    return {
        "experiment_id": baseline_id,
        "geometry_hash": record.get("geometry_hash"),
        "parameters": record.get("parameters", {}),
        "metrics": record.get("metrics", {}),
    }


def build_comparison(
    baseline_id: str,
    registry: Registry,
    root: str | Path,
    config: ReviewConfig,
) -> dict[str, Any]:
    root = Path(root)
    best = registry.best
    candidate = None
    if best is not None:
        for record in query(root, campaign_id=registry.campaign_id):
            if record["experiment_id"] == best.experiment_id:
                candidate = record
                break
    optimized = {
        "experiment_id": best.experiment_id if best else None,
        "geometry_hash": best.geometry_hash if best else None,
        "metrics": candidate.get("metrics", {}) if candidate else {},
        "parameter_changes": candidate.get("parameter_changes", {}) if candidate else {},
        "evaluator": candidate.get("evaluator", {}) if candidate else {},
    }
    limitations = list(registry.limitations)
    if best is not None and best.metric_value is None:
        limitations.insert(0, "Metric value missing; no numeric comparison claimed.")
    limitations.append(
        "Baseline and optimized values are recorded outputs, not physical validation."
    )
    return {
        "schema_version": "review-comparison-v1",
        "campaign_id": registry.campaign_id,
        "baseline": _baseline(root, baseline_id),
        "optimized": optimized,
        "metric": {
            "name": registry.metric_name,
            "value": best.metric_value if best else None,
        },
        "limitations": limitations,
        "final_export_formats": list(config.final_export_formats),
    }
