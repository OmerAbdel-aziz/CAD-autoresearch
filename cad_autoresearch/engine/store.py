"""File-based experiment store for M2 campaigns.

Records and the index are JSON and written atomically.  The baseline record
`experiments/B0/experiment.json` is never modified by this module.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Mapping

from ..evaluation.report import utc_now_iso, write_json_atomic

INDEX_NAME = "index.json"
INDEX_SCHEMA = "experiment-index-v1"


def make_record(
    experiment_id: str,
    campaign_id: str,
    *,
    parent_experiment: str | None,
    strategy: str,
    hypothesis: str,
    parameter_changes: dict[str, Any],
    authoritative_parameters: dict[str, float],
    configuration: dict[str, Any],
    geometry_hash: str,
    evaluator: dict[str, Any],
    validation_status: str,
    decision: str,
    status: str = "completed",
    metrics: dict[str, Any] | None = None,
    checks: list[dict[str, Any]] | None = None,
    limitations: list[str] | None = None,
    failure_reason: list[str] | None = None,
    artifacts: dict[str, str] | None = None,
    created_at: str | None = None,
    completed_at: str | None = None,
) -> dict[str, Any]:
    """Build a version-2 experiment record."""

    return {
        "experiment_schema_version": "2.0",
        "experiment_id": experiment_id,
        "campaign_id": campaign_id,
        "parent_experiment": parent_experiment,
        "strategy": strategy,
        "hypothesis": hypothesis,
        "parameter_changes": dict(parameter_changes),
        "authoritative_parameters": dict(authoritative_parameters),
        "configuration": dict(configuration),
        "geometry_hash": geometry_hash,
        "evaluator": dict(evaluator),
        "validation_status": validation_status,
        "decision": decision,
        "status": status,
        "failure_reason": list(failure_reason) if failure_reason else None,
        "metrics": dict(metrics) if metrics else {},
        "checks": list(checks) if checks else [],
        "limitations": list(limitations) if limitations else [],
        "artifacts": dict(artifacts) if artifacts else {},
        "created_at": created_at or utc_now_iso(),
        "completed_at": completed_at or utc_now_iso(),
    }


def experiment_id(campaign_id: str, ordinal: int) -> str:
    """Return the deterministic ID for an ordinal in a campaign."""

    return f"{campaign_id}-{ordinal:03d}"


def record_path(root: str | Path, campaign_id: str, experiment: str) -> Path:
    return Path(root) / campaign_id / experiment / "experiment.json"


def write_record(root: str | Path, record: Mapping[str, Any]) -> Path:
    path = record_path(root, record["campaign_id"], record["experiment_id"])
    write_json_atomic(path, dict(record))
    return path


def read_record(root: str | Path, campaign_id: str, experiment: str) -> dict[str, Any]:
    path = record_path(root, campaign_id, experiment)
    if any(".backup." in part for part in path.parts):
        raise FileNotFoundError(f"archived record is not addressable: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def load_index(root: str | Path) -> dict[str, Any]:
    path = Path(root) / INDEX_NAME
    if not path.is_file():
        return {"schema_version": INDEX_SCHEMA, "campaigns": {}, "experiments": {}}
    index = json.loads(path.read_text(encoding="utf-8"))
    index.setdefault("schema_version", INDEX_SCHEMA)
    index.setdefault("campaigns", {})
    index.setdefault("experiments", {})
    return index


def _write_index(root: str | Path, index: Mapping[str, Any]) -> Path:
    path = Path(root) / INDEX_NAME
    write_json_atomic(path, dict(index))
    return path


def register_record(root: str | Path, record: Mapping[str, Any]) -> Path:
    """Write a record and add its summary to the index."""

    path = write_record(root, record)
    index = load_index(root)
    index["experiments"][record["experiment_id"]] = {
        "campaign_id": record["campaign_id"],
        "status": record["status"],
        "decision": record["decision"],
        "geometry_hash": record["geometry_hash"],
    }
    _write_index(root, index)
    return path


def register_campaign(
    root: str | Path,
    campaign_id: str,
    experiment_ids: list[str],
    strategy: str,
    evaluator: str = "geometry-only",
) -> Path:
    """Write a campaign definition with its deterministic experiment IDs."""

    path = Path(root) / campaign_id / "campaign.json"
    write_json_atomic(
        path,
        {
            "campaign_id": campaign_id,
            "strategy": strategy,
            "evaluator": evaluator,
            "experiment_ids": list(experiment_ids),
        },
    )
    index = load_index(root)
    index["campaigns"][campaign_id] = {
        "strategy": strategy,
        "evaluator": evaluator,
        "experiment_ids": list(experiment_ids),
    }
    _write_index(root, index)
    return path


def query(
    root: str | Path,
    *,
    campaign_id: str | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    """Return version-2 records, optionally filtered by campaign or status."""

    records: list[dict[str, Any]] = []
    for path in sorted(Path(root).glob("*/*/experiment.json")):
        if any(".backup." in part for part in path.parts):
            continue
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if record.get("experiment_schema_version") != "2.0":
            continue
        if campaign_id is not None and record.get("campaign_id") != campaign_id:
            continue
        if status is not None and record.get("status") != status:
            continue
        records.append(record)
    return sorted(records, key=lambda item: item["experiment_id"])


def resume(root: str | Path, campaign_id: str) -> list[str]:
    """Return planned experiment IDs that have no completed/failed record."""

    path = Path(root) / campaign_id / "campaign.json"
    if not path.is_file():
        raise FileNotFoundError(f"campaign not found: {campaign_id}")
    planned = json.loads(path.read_text(encoding="utf-8"))["experiment_ids"]
    recorded = {
        record["experiment_id"]
        for record in query(root, campaign_id=campaign_id)
        if record.get("status") in {"completed", "failed"}
    }
    return [item for item in planned if item not in recorded]


def archive_campaign(root: str | Path, campaign_id: str) -> Path:
    """Rename a campaign directory to a UTC-stamped backup; never delete it."""

    path = Path(root) / campaign_id
    if not path.is_dir():
        raise FileNotFoundError(f"campaign not found: {campaign_id}")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    candidate = path.with_name(f"{campaign_id}.backup.{stamp}")
    suffix = 1
    while candidate.exists():
        candidate = path.with_name(f"{campaign_id}.backup.{stamp}-{suffix}")
        suffix += 1
    path.rename(candidate)
    return candidate
