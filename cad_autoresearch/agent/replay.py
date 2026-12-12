"""Record and replay LLM proposal decisions."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
from typing import Any

from ..evaluation.report import utc_now_iso, write_json_atomic
from .schema import Proposal


def _to_dict(proposal: Proposal) -> dict[str, Any]:
    value = asdict(proposal)
    value["evidence"] = list(proposal.evidence)
    return value


def _from_dict(data: dict[str, Any]) -> Proposal:
    value = dict(data)
    value["evidence"] = tuple(value.get("evidence", ()))
    return Proposal(**value)


def write_replay(
    root: str | Path,
    campaign_id: str,
    proposal: Proposal,
    prompt: str,
    response: str,
    settings: dict[str, Any],
) -> Path:
    payload = {
        "schema_version": "agent-replay-v1",
        "campaign_id": campaign_id,
        "created_at": utc_now_iso(),
        "proposal": _to_dict(proposal),
        "prompt": prompt,
        "response": response,
        "settings": dict(settings),
    }
    digest = proposal.response_sha256.replace("sha256:", "")[:16]
    path = Path(root) / "experiments" / "agent" / campaign_id / f"{digest}.json"
    write_json_atomic(path, payload)
    return path


def load_replay(path: str | Path) -> dict[str, Any]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    payload["proposal"] = _from_dict(payload["proposal"])
    return payload


def compare_replay(record: dict[str, Any], proposal: Proposal) -> dict[str, Any]:
    stored = record["proposal"]
    matches = stored == proposal
    differences: list[str] = []
    if not matches:
        for field in stored.__dataclass_fields__:
            if getattr(stored, field) != getattr(proposal, field):
                differences.append(field)
    return {"matches": matches, "differences": differences}
