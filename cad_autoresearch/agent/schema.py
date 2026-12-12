"""Proposal schema and guardrails for the M5 research agent."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
from typing import Any, Mapping

from ..engine.design_space import DesignSpace


class ProposalError(ValueError):
    """Raised when a model proposal violates the agent contract."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__(
            "Invalid proposal:\n" + "\n".join(f"  - {e}" for e in self.errors)
        )


@dataclass(frozen=True)
class AgentConfig:
    schema_version: str
    provider: str
    model: str | None
    temperature: float
    max_tokens: int
    token_cap: int


@dataclass(frozen=True)
class Proposal:
    campaign_id: str
    parent_experiment: str
    parameter_changes: dict[str, dict[str, float]]
    hypothesis: str
    expected_effect: str
    evidence: tuple[str, ...]
    model: str
    prompt_sha256: str
    response_sha256: str


def load_agent_config(path: str | Path) -> AgentConfig:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ProposalError([f"cannot read {path}: {exc}"]) from exc
    except json.JSONDecodeError as exc:
        raise ProposalError([f"{path}: invalid JSON: {exc.msg}"]) from exc
    if not isinstance(data, Mapping):
        raise ProposalError(["agent config root must be a JSON object"])

    errors: list[str] = []
    version = data.get("schema_version")
    provider = data.get("provider")
    model = data.get("model")
    temperature = data.get("temperature")
    max_tokens = data.get("max_tokens")
    token_cap = data.get("token_cap")
    if version != "agent-conditions-v1":
        errors.append("schema_version: only 'agent-conditions-v1' is supported")
    if provider != "opencode":
        errors.append("provider: only 'opencode' is supported in M5")
    if model is not None and (not isinstance(model, str) or not model):
        errors.append("model: must be null or a non-empty string")
    if not isinstance(temperature, (int, float)) or isinstance(temperature, bool) or temperature < 0:
        errors.append("temperature: must be >= 0")
    if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) or max_tokens < 1:
        errors.append("max_tokens: must be a positive integer")
    if not isinstance(token_cap, int) or isinstance(token_cap, bool) or token_cap < 1:
        errors.append("token_cap: must be a positive integer")
    if errors:
        raise ProposalError(errors)
    return AgentConfig(version, provider, model, float(temperature), max_tokens, token_cap)


def validate_proposal(
    data: Any, space: DesignSpace, known_experiments: set[str]
) -> Proposal:
    errors: list[str] = []
    if not isinstance(data, Mapping):
        raise ProposalError(["proposal must be a JSON object"])

    allowed = {
        "campaign_id", "parent_experiment", "parameter_changes", "hypothesis",
        "expected_effect", "evidence", "model", "prompt_sha256", "response_sha256",
    }
    extra = set(data) - allowed
    if extra:
        errors.append(f"unexpected fields (model must not decide): {sorted(extra)}")

    campaign = data.get("campaign_id")
    parent = data.get("parent_experiment")
    hypothesis = data.get("hypothesis")
    effect = data.get("expected_effect")
    model = data.get("model")
    prompt_hash = data.get("prompt_sha256")
    response_hash = data.get("response_sha256")
    for name, value in (
        ("campaign_id", campaign), ("hypothesis", hypothesis),
        ("expected_effect", effect), ("model", model),
        ("prompt_sha256", prompt_hash), ("response_sha256", response_hash),
    ):
        if not isinstance(value, str) or not value:
            errors.append(f"{name}: must be a non-empty string")
    if parent not in known_experiments:
        errors.append(f"parent_experiment: unknown '{parent}'")

    bounds = {parameter.id: parameter for parameter in space.parameters}
    changes = data.get("parameter_changes")
    clean_changes: dict[str, dict[str, float]] = {}
    if not isinstance(changes, Mapping) or not changes:
        errors.append("parameter_changes: must be a non-empty object")
    else:
        for path, change in changes.items():
            if path not in bounds:
                errors.append(f"parameter_changes: unknown parameter '{path}'")
                continue
            if not isinstance(change, Mapping):
                errors.append(f"parameter_changes.{path}: must be an object")
                continue
            values = {}
            for key in ("from", "to"):
                value = change.get(key)
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    errors.append(f"parameter_changes.{path}.{key}: must be finite")
                else:
                    values[key] = float(value)
            if set(values) == {"from", "to"}:
                low, high = bounds[path].min, bounds[path].max
                if not low <= values["to"] <= high:
                    errors.append(f"parameter_changes.{path}.to: {values['to']} outside [{low}, {high}]")
                clean_changes[path] = values

    evidence = data.get("evidence")
    clean_evidence: tuple[str, ...] = ()
    if not isinstance(evidence, list) or not evidence:
        errors.append("evidence: must be a non-empty list")
    else:
        clean_evidence = tuple(evidence)
        for item in clean_evidence:
            if item not in known_experiments:
                errors.append(f"evidence: unknown experiment '{item}'")

    if errors:
        raise ProposalError(errors)
    return Proposal(
        campaign_id=campaign,
        parent_experiment=parent,
        parameter_changes=clean_changes,
        hypothesis=hypothesis,
        expected_effect=effect,
        evidence=clean_evidence,
        model=model,
        prompt_sha256=prompt_hash,
        response_sha256=response_hash,
    )


def proposal_to_dict(proposal: Proposal) -> dict[str, Any]:
    value = asdict(proposal)
    value["evidence"] = list(proposal.evidence)
    return value
