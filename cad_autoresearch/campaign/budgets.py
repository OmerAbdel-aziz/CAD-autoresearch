"""Budget accounting and stop rules for autonomous campaigns."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any, Mapping


@dataclass(frozen=True)
class BudgetState:
    experiments_run: int = 0
    core_hours: float = 0.0
    strikes: int = 0


@dataclass(frozen=True)
class BudgetConfig:
    schema_version: str
    max_experiments: int
    core_hour_cap: float
    strike_limit: int
    evaluator_costs_hours: dict[str, float]


def load_campaign_config(path: str | Path) -> BudgetConfig:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"cannot read {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path}: invalid JSON: {exc.msg}") from exc
    if not isinstance(data, Mapping):
        raise ValueError("campaign config root must be a JSON object")

    version = data.get("schema_version")
    maximum = data.get("max_experiments")
    cap = data.get("core_hour_cap")
    strikes = data.get("strike_limit")
    costs = data.get("evaluator_costs_hours")
    errors: list[str] = []
    if version != "campaign-conditions-v1":
        errors.append("schema_version: only 'campaign-conditions-v1' is supported")
    if not isinstance(maximum, int) or isinstance(maximum, bool) or maximum < 1:
        errors.append("max_experiments: must be a positive integer")
    if not isinstance(cap, (int, float)) or isinstance(cap, bool) or not math.isfinite(cap) or cap <= 0:
        errors.append("core_hour_cap: must be > 0")
    if not isinstance(strikes, int) or isinstance(strikes, bool) or strikes < 1:
        errors.append("strike_limit: must be a positive integer")
    if not isinstance(costs, Mapping) or not costs:
        errors.append("evaluator_costs_hours: must be a non-empty object")
    else:
        for name, value in costs.items():
            if not isinstance(value, (int, float)) or isinstance(value, bool) or value < 0:
                errors.append(f"evaluator_costs_hours.{name}: must be >= 0")
    if errors:
        raise ValueError("Invalid campaign config:\n  - " + "\n  - ".join(errors))
    return BudgetConfig(version, maximum, float(cap), strikes, dict(costs))


def record_attempt(
    config: BudgetConfig,
    state: BudgetState,
    *,
    evaluator: str,
    improving: bool,
) -> BudgetState:
    cost = config.evaluator_costs_hours.get(evaluator, config.core_hour_cap)
    return BudgetState(
        experiments_run=state.experiments_run + 1,
        core_hours=state.core_hours + cost,
        strikes=0 if improving else state.strikes + 1,
    )


def should_stop(config: BudgetConfig, state: BudgetState) -> dict[str, Any]:
    reasons: list[str] = []
    if state.experiments_run >= config.max_experiments:
        reasons.append("experiments")
    if state.core_hours >= config.core_hour_cap:
        reasons.append("core_hours")
    if state.strikes >= config.strike_limit:
        reasons.append("strikes")
    return {"stop": bool(reasons), "reasons": reasons}
