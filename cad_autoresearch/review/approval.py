"""Human approval gate for the final design."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..campaign.registry import Registry
from ..evaluation.report import utc_now_iso, write_json_atomic


class ApprovalError(ValueError):
    """Raised when approval is incomplete or conflicting."""


def approve(
    root: str | Path,
    reviewer: str,
    candidate: str,
    rationale: str,
    registry: Registry,
    *,
    supersede: bool = False,
) -> dict[str, Any]:
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ApprovalError("reviewer must be a non-empty string")
    if not isinstance(rationale, str) or not rationale.strip():
        raise ApprovalError("rationale must be a non-empty string")
    best = registry.best
    if best is None or candidate != best.experiment_id or best.decision != "valid":
        raise ApprovalError("candidate must be the current valid best candidate")

    path = Path(root) / "final" / "approval.json"
    previous: dict[str, Any] | None = None
    if path.is_file():
        import json

        previous = json.loads(path.read_text(encoding="utf-8"))
        if not supersede:
            raise ApprovalError("an approval already exists; pass supersede=True")
    record = {
        "schema_version": "approval-v1",
        "campaign_id": registry.campaign_id,
        "reviewer": reviewer.strip(),
        "rationale": rationale.strip(),
        "candidate": candidate,
        "geometry_hash": best.geometry_hash,
        "decision": "approved",
        "created_at": utc_now_iso(),
        "supersedes": previous["geometry_hash"] if previous else None,
    }
    write_json_atomic(path, record)
    return record
