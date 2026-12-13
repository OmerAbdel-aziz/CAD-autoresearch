"""Build demo state from real M2 records (pure Python)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Mapping

from ..engine.store import query


@dataclass(frozen=True)
class DemoConfig:
    schema_version: str
    experiment_id: str
    campaign_id: str
    evaluator: str
    metric_name: str
    metric_unit: str


def load_demo_config(path: str | Path) -> DemoConfig:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    metric = data.get("metric") or {}
    return DemoConfig(
        schema_version=data.get("schema_version", ""),
        experiment_id=data.get("experiment_id", "C1-001"),
        campaign_id=data.get("campaign_id", "C1"),
        evaluator=data.get("evaluator", "geometry-only"),
        metric_name=metric.get("name", "envelope_clearance_mm"),
        metric_unit=metric.get("unit", "mm"),
    )


def _approval(root: Path) -> dict[str, Any]:
    path = root / "final" / "approval.json"
    if not path.is_file():
        return {"decision": "pending"}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"decision": "pending"}


def build_demo_state(root: str | Path, config: DemoConfig) -> dict[str, Any]:
    root = Path(root)
    records = query(root, campaign_id=config.campaign_id)
    current_path = root / "final" / "demo_current.json"
    experiment = config.experiment_id
    if current_path.is_file():
        try:
            experiment = json.loads(current_path.read_text(encoding="utf-8")).get(
                "experiment_id", experiment
            )
        except (OSError, json.JSONDecodeError):
            pass
    selected = next(
        (record for record in records if record["experiment_id"] == experiment),
        None,
    )
    limitations: list[str] = []
    if selected is None:
        limitations.append("No experiment record available — values are missing.")

    artifacts = selected.get("artifacts", {}) if selected else {}
    metrics = selected.get("metrics", {}) if selected else {}
    metric_value = metrics.get(config.metric_name)
    card = {
        "experiment_id": selected["experiment_id"] if selected else None,
        "campaign_id": config.campaign_id,
        "parent_experiment": selected.get("parent_experiment") if selected else None,
        "geometry_hash": selected.get("geometry_hash") if selected else None,
        "evaluator": selected.get("evaluator") if selected else {"name": config.evaluator},
        "decision": selected.get("decision") if selected else None,
        "status": selected.get("status") if selected else None,
        "metric": {
            "name": config.metric_name,
            "value": metric_value,
            "unit": config.metric_unit,
        },
        "parameter_changes": selected.get("parameter_changes", {}) if selected else {},
        "artifacts": artifacts,
    }
    lineage = ["B0"]
    if selected:
        lineage.extend([selected["experiment_id"], "evaluator verdict"])
    state = {
        "schema_version": "demo-state-v1",
        "card": card,
        "lineage": lineage,
        "campaign": {
            "id": config.campaign_id,
            "experiments": len(records),
            "valid": sum(1 for r in records if r.get("decision") == "valid"),
            "invalid": sum(1 for r in records if r.get("decision") != "valid"),
        },
        "viewer": {
            "experiment_id": card["experiment_id"],
            "stl": artifacts.get("stl"),
            "preview_png": artifacts.get("preview_png"),
        },
        "events": [
            {
                "experiment_id": r["experiment_id"],
                "decision": r.get("decision"),
                "hypothesis": r.get("hypothesis", ""),
            }
            for r in records
        ],
        "approval": _approval(root),
        "limitations": limitations or [
            "Values are recorded outputs, not physical validation."
        ],
    }
    return state
