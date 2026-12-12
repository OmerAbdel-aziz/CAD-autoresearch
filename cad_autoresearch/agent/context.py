"""Build LLM context from recorded experiments (pure Python)."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from ..engine.design_space import DesignSpace
from ..engine.store import query


@dataclass(frozen=True)
class HistoryContext:
    campaign_id: str
    records: tuple[dict[str, Any], ...]
    known_experiments: frozenset[str]


def build_context(root: str | Path, campaign_id: str) -> HistoryContext:
    records = query(root, campaign_id=campaign_id)
    known = {"B0"}
    known.update(record["experiment_id"] for record in records)
    return HistoryContext(
        campaign_id=campaign_id,
        records=tuple(records),
        known_experiments=frozenset(known),
    )


def context_to_prompt(context: HistoryContext, space: DesignSpace) -> str:
    payload = {
        "task": "Propose one bounded parameter change for the next fan experiment.",
        "design_space": {
            parameter.id: {
                "min": parameter.min,
                "max": parameter.max,
                "unit": parameter.unit,
            }
            for parameter in space.parameters
        },
        "experiments": [
            {
                "experiment_id": record["experiment_id"],
                "parent_experiment": record.get("parent_experiment"),
                "decision": record.get("decision"),
                "status": record.get("status"),
                "parameter_changes": record.get("parameter_changes", {}),
                "metrics": record.get("metrics", {}),
                "failure_reason": record.get("failure_reason"),
            }
            for record in context.records
        ],
        "known_experiments": sorted(context.known_experiments),
        "rules": [
            "Return only the JSON proposal schema.",
            "Do not invent experiment IDs or measured values.",
            "Do not return validity, decision, or promotion fields.",
        ],
    }
    return json.dumps(payload, indent=2, sort_keys=True)
