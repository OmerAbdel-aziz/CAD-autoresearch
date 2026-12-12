"""Autonomous campaign orchestration for M6."""

from __future__ import annotations

from dataclasses import asdict
import json
from pathlib import Path
from typing import Any, Callable, Mapping

from ..agent.context import build_context
from ..agent.schema import Proposal
from ..cad.generator import generate_design
from ..config import ConfigError, FanConfig, parse_config
from ..engine.design_space import DesignSpace, baseline_point, build_config, mutate, validate_point
from ..engine.evaluator import EvaluationResult
from ..engine.store import (
    archive_campaign,
    experiment_id,
    make_record,
    query,
    register_record,
)
from ..evaluation.report import geometry_hash, write_json_atomic
from .budgets import BudgetConfig, BudgetState, record_attempt, should_stop
from .registry import Registry, load_registry, update_registry, write_registry


def _state_path(root: Path, campaign_id: str) -> Path:
    return root / "experiments" / "autonomous" / campaign_id / "campaign_state.json"


def _load_state(root: Path, campaign_id: str) -> BudgetState:
    path = _state_path(root, campaign_id)
    if not path.is_file():
        return BudgetState()
    data = json.loads(path.read_text(encoding="utf-8"))
    return BudgetState(**data)


def _metric_name(evaluator: Any) -> str | None:
    return {
        "openfoam-cfd": "efficiency",
        "xfoil-2d": "cl_max",
        "geometry-only": None,
    }.get(getattr(evaluator, "name", ""), None)


def _point_from_proposal(
    proposal: Any, space: DesignSpace
) -> dict[str, float]:
    point = baseline_point(space)
    if isinstance(proposal, Proposal):
        for path, change in proposal.parameter_changes.items():
            point = mutate(point, path, change["to"])
    elif isinstance(proposal, Mapping):
        point = dict(proposal)
    else:
        raise TypeError("proposer must return a Proposal or an authoritative parameter map")
    validate_point(space, point)
    return point


def run_autonomous(
    root: str | Path,
    campaign_id: str,
    *,
    proposer: Callable[[Any], Any],
    evaluator: Any,
    fan_config: FanConfig,
    design_space: DesignSpace,
    config: BudgetConfig,
    force: bool = False,
    generator: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Run a budgeted autonomous campaign with injected proposer/evaluator."""

    root = Path(root)
    campaign_root = root / "experiments" / "autonomous" / campaign_id
    if force and campaign_root.is_dir():
        archive_campaign(root / "experiments" / "autonomous", campaign_id)
    campaign_root.mkdir(parents=True, exist_ok=True)

    state = BudgetState() if force else _load_state(root, campaign_id)
    registry_path = campaign_root / "registry.json"
    registry = load_registry(registry_path) if registry_path.is_file() else Registry(
        campaign_id=campaign_id, metric_name=_metric_name(evaluator)
    )

    attempts: list[dict[str, Any]] = []
    stop = should_stop(config, state)
    while not stop["stop"]:
        experiment = experiment_id(campaign_id, state.experiments_run + 1)
        record_dir = root / "experiments" / campaign_id / experiment
        record_dir.mkdir(parents=True, exist_ok=True)
        output_dir = root / "exports" / experiment
        artifacts: dict[str, str] = {}

        try:
            context = build_context(root, campaign_id)
            proposal = proposer(context)
            point = _point_from_proposal(proposal, design_space)
            configuration = build_config(design_space, point)
            config_path = record_dir / "config.json"
            write_json_atomic(config_path, configuration)
            artifacts["config_json"] = str(config_path)
            parsed = parse_config(configuration)
        except (ConfigError, ValueError, TypeError) as exc:
            record = make_record(
                experiment, campaign_id,
                parent_experiment="B0", strategy="agent",
                hypothesis="invalid proposal", parameter_changes={},
                authoritative_parameters={}, configuration={},
                geometry_hash="", evaluator={"name": getattr(evaluator, "name", "unknown")},
                validation_status="failed", decision="invalid", status="failed",
                failure_reason=[f"proposal_invalid: {exc}"], artifacts=artifacts,
            )
            register_record(root, record)
            attempts.append({"experiment_id": experiment, "decision": "invalid"})
            improving = False
        else:
            digest = geometry_hash(parsed)
            (generator or generate_design)(
                config_path=config_path,
                output_dir=output_dir,
                experiments_dir=root / "experiments",
                experiment_name=experiment,
                write_experiment_record=False,
            )
            artifacts.update({
                "fcstd": str(output_dir / f"{experiment}.FCStd"),
                "validation_json": str(output_dir / "validation.json"),
            })
            result: EvaluationResult = evaluator.evaluate(parsed, output_dir)
            passed = result.status == "pass"
            record = make_record(
                experiment, campaign_id,
                parent_experiment="B0", strategy="agent",
                hypothesis=getattr(proposal, "hypothesis", "agent proposal"),
                parameter_changes=getattr(proposal, "parameter_changes", {}),
                authoritative_parameters=point, configuration=configuration,
                geometry_hash=digest, evaluator=result.provenance,
                validation_status="passed" if passed else "failed",
                decision="valid" if passed else "invalid",
                status="completed", failure_reason=result.failure_reason,
                metrics=result.measurements, checks=list(result.checks),
                limitations=list(result.limitations), artifacts=artifacts,
            )
            register_record(root, record)
            improving = passed and _is_improving(registry, record)
            registry = update_registry(registry, record)
            attempts.append({
                "experiment_id": experiment,
                "decision": record["decision"],
            })

        state = record_attempt(
            config, state, evaluator=getattr(evaluator, "name", "unknown"),
            improving=improving,
        )
        write_json_atomic(_state_path(root, campaign_id), asdict(state))
        write_registry(root, registry)
        stop = should_stop(config, state)

    report = {
        "campaign_id": campaign_id,
        "attempts": state.experiments_run,
        "new_attempts": len(attempts),
        "stop_reasons": stop["reasons"],
        "state": asdict(state),
        "best": asdict(registry.best) if registry.best else None,
        "limitations": list(registry.limitations),
        "entries": attempts,
    }
    write_json_atomic(campaign_root / "report.json", report)
    return report


def _is_improving(registry: Registry, record: Mapping[str, Any]) -> bool:
    if registry.best is None:
        return True
    if registry.metric_name is None:
        return False
    metrics = record.get("metrics") or {}
    value = metrics.get(registry.metric_name)
    best_value = registry.best.metric_value
    if not isinstance(value, (int, float)) or best_value is None:
        return False
    return float(value) > float(best_value)
