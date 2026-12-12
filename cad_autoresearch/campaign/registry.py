"""Best-candidate registry for autonomous campaigns."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Mapping

from ..evaluation.report import write_json_atomic


@dataclass(frozen=True)
class BestCandidate:
    experiment_id: str
    geometry_hash: str
    metric_name: str | None
    metric_value: float | None
    decision: str = "valid"


@dataclass(frozen=True)
class Registry:
    campaign_id: str
    metric_name: str | None
    best: BestCandidate | None = None
    history: tuple[str, ...] = ()
    limitations: tuple[str, ...] = ()


def _metric_value(
    record: Mapping[str, Any], metric_name: str | None
) -> float | None:
    if metric_name is None:
        return None
    metrics = record.get("metrics") or {}
    value = metrics.get(metric_name)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def update_registry(
    registry: Registry, record: Mapping[str, Any]
) -> Registry:
    if record.get("decision") != "valid":
        return registry
    if registry.metric_name is not None:
        value = _metric_value(record, registry.metric_name)
        if value is None:
            return registry
        if registry.best is not None and value <= (registry.best.metric_value or 0.0):
            return Registry(
                registry.campaign_id, registry.metric_name, registry.best,
                registry.history + (record["experiment_id"],), registry.limitations,
            )
    best = BestCandidate(
        experiment_id=record["experiment_id"],
        geometry_hash=record.get("geometry_hash", ""),
        metric_name=registry.metric_name,
        metric_value=_metric_value(record, registry.metric_name),
    )
    limitations = registry.limitations
    if registry.metric_name is None:
        limitations = limitations + ("No performance ranking was possible.",)
    return Registry(
        registry.campaign_id, registry.metric_name, best,
        registry.history + (record["experiment_id"],), limitations,
    )


def _to_dict(registry: Registry) -> dict[str, Any]:
    value = asdict(registry)
    value["history"] = list(registry.history)
    value["limitations"] = list(registry.limitations)
    return value


def write_registry(root: str | Path, registry: Registry) -> Path:
    path = Path(root) / "experiments" / "autonomous" / registry.campaign_id / "registry.json"
    write_json_atomic(path, _to_dict(registry))
    return path


def load_registry(path: str | Path) -> Registry:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    best = payload.get("best")
    return Registry(
        campaign_id=payload["campaign_id"],
        metric_name=payload.get("metric_name"),
        best=BestCandidate(**best) if best else None,
        history=tuple(payload.get("history", ())),
        limitations=tuple(payload.get("limitations", ())),
    )
