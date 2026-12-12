"""OFAT campaign enumeration and deterministic dry-run reporting."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..config import ConfigError, parse_config
from ..evaluation.report import geometry_hash
from .design_space import (
    DesignSpace,
    baseline_point,
    build_config,
    load_design_space,
    mutate,
)
from .store import experiment_id


@dataclass(frozen=True)
class Candidate:
    experiment_id: str
    campaign_id: str
    authoritative_parameters: dict[str, float]
    parameter_changes: dict[str, dict[str, float]]
    hypothesis: str


def enumerate_ofat(space: DesignSpace, campaign_id: str = "C1") -> tuple[Candidate, ...]:
    """Enumerate B0 plus one low/high variant of each parameter, deterministically."""

    baseline = baseline_point(space)
    candidates = [
        Candidate("B0", campaign_id, dict(baseline), {}, "Baseline B0")
    ]
    ordinal = 1
    for parameter in sorted(space.parameters, key=lambda item: item.id):
        for level, value in (("low", parameter.min), ("high", parameter.max)):
            point = mutate(baseline, parameter.id, value)
            candidates.append(
                Candidate(
                    experiment_id(campaign_id, ordinal),
                    campaign_id,
                    point,
                    {parameter.id: {"from": baseline[parameter.id], "to": value}},
                    f"OFAT: {parameter.id} from {baseline[parameter.id]} "
                    f"to {value} ({level} bound)",
                )
            )
            ordinal += 1
    return tuple(candidates)


def dry_run_report(
    design_space_path: str | Path, campaign_id: str = "C1"
) -> dict[str, Any]:
    """Build every planned configuration and report validity/hash without FreeCAD."""

    space = load_design_space(design_space_path)
    entries: list[dict[str, Any]] = []
    for candidate in enumerate_ofat(space, campaign_id):
        configuration = build_config(space, candidate.authoritative_parameters)
        try:
            config = parse_config(configuration)
        except ConfigError as exc:
            valid, error, digest = False, str(exc), None
        else:
            valid, error, digest = True, None, geometry_hash(config)
        entries.append(
            {
                "experiment_id": candidate.experiment_id,
                "hypothesis": candidate.hypothesis,
                "parameter_changes": candidate.parameter_changes,
                "configuration": configuration,
                "config_valid": valid,
                "config_error": error,
                "geometry_hash": digest,
            }
        )
    return {
        "campaign_id": campaign_id,
        "total": len(entries),
        "entries": tuple(entries),
    }
