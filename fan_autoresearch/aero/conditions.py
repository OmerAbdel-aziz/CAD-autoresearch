"""Documented operating conditions for 2D fan-blade section analysis.

Pure Python: no XFOIL, FreeCAD, or external packages.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any, Mapping

from ..config import FanConfig


class AeroConfigError(ValueError):
    """Raised when aerodynamic operating conditions are invalid."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__(
            "Invalid aero configuration:\n" + "\n".join(f"  - {e}" for e in self.errors)
        )


@dataclass(frozen=True)
class AeroConditions:
    schema_version: str
    baseline_config: str
    temperature_c: float
    nu_m2_s: float
    aoa_min_deg: float
    aoa_max_deg: float
    aoa_step_deg: float
    ncrit: float
    mach_max: float
    max_iterations: int
    raw: dict[str, Any]


@dataclass(frozen=True)
class StationCondition:
    fraction: float
    radius_mm: float
    chord_mm: float
    speed_m_s: float
    re: float


def load_aero_conditions(path: str | Path) -> AeroConditions:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise AeroConfigError([f"cannot read {path}: {exc}"]) from exc
    except json.JSONDecodeError as exc:
        raise AeroConfigError([f"{path}: invalid JSON: {exc.msg}"]) from exc
    return parse_aero_conditions(data)


def parse_aero_conditions(data: Any) -> AeroConditions:
    if not isinstance(data, Mapping):
        raise AeroConfigError(["root must be a JSON object"])
    errors: list[str] = []

    schema_version = _string(data, "schema_version", "schema_version", errors)
    baseline = _string(data, "baseline_config", "baseline_config", errors)
    if schema_version is not None and schema_version != "aero-conditions-v1":
        errors.append("schema_version: only 'aero-conditions-v1' is supported")

    air = _mapping(data, "air", "air", errors)
    temperature = _number(air, "temperature_c", "air.temperature_c", errors)
    nu = _number(air, "kinematic_viscosity_m2_s", "air.kinematic_viscosity_m2_s", errors)
    if nu is not None and nu <= 0.0:
        errors.append("air.kinematic_viscosity_m2_s: must be > 0")
    if temperature is not None and temperature <= -273.15:
        errors.append("air.temperature_c: must be above absolute zero")

    aoa = _mapping(data, "aoa", "aoa", errors)
    minimum = _number(aoa, "min_deg", "aoa.min_deg", errors)
    maximum = _number(aoa, "max_deg", "aoa.max_deg", errors)
    step = _number(aoa, "step_deg", "aoa.step_deg", errors)
    if None not in (minimum, maximum) and minimum >= maximum:
        errors.append("aoa.min_deg: must be less than aoa.max_deg")
    if step is not None and step <= 0.0:
        errors.append("aoa.step_deg: must be > 0")
    if None not in (minimum, maximum, step) and step > maximum - minimum:
        errors.append("aoa.step_deg: must not exceed the sweep range")

    xfoil = _mapping(data, "xfoil", "xfoil", errors)
    ncrit = _number(xfoil, "ncrit", "xfoil.ncrit", errors, minimum=0.0)
    mach = _number(xfoil, "mach_max", "xfoil.mach_max", errors, minimum=0.0)
    iterations = _integer(xfoil, "max_iterations", "xfoil.max_iterations", errors, minimum=1)

    if errors:
        raise AeroConfigError(errors)
    assert None not in (
        schema_version, baseline, temperature, nu, minimum, maximum, step,
        ncrit, mach, iterations,
    )
    return AeroConditions(
        schema_version=schema_version,
        baseline_config=baseline,
        temperature_c=temperature,
        nu_m2_s=nu,
        aoa_min_deg=minimum,
        aoa_max_deg=maximum,
        aoa_step_deg=step,
        ncrit=ncrit,
        mach_max=mach,
        max_iterations=iterations,
        raw=dict(data),
    )


def aoa_sweep(conditions: AeroConditions) -> tuple[float, ...]:
    """Return the inclusive AoA sweep, free of float accumulation drift."""

    count = int(round((conditions.aoa_max_deg - conditions.aoa_min_deg)
                      / conditions.aoa_step_deg)) + 1
    values = [
        round(conditions.aoa_min_deg + index * conditions.aoa_step_deg, 10)
        for index in range(count)
    ]
    values[-1] = round(conditions.aoa_max_deg, 10)
    return tuple(values)


def station_conditions(
    config: FanConfig, conditions: AeroConditions
) -> tuple[StationCondition, ...]:
    """Compute local speed and Reynolds number for each design station."""

    result: list[StationCondition] = []
    revolutions_per_second = config.operating.rpm / 60.0
    for station in config.blade.stations:
        radius_m = station.radius_mm / 1000.0
        chord_m = station.chord_mm / 1000.0
        speed = 2.0 * math.pi * radius_m * revolutions_per_second
        result.append(
            StationCondition(
                fraction=station.fraction,
                radius_mm=station.radius_mm,
                chord_mm=station.chord_mm,
                speed_m_s=speed,
                re=speed * chord_m / conditions.nu_m2_s,
            )
        )
    return tuple(result)


def _mapping(data: Mapping[str, Any], key: str, path: str, errors: list[str]) -> Mapping[str, Any]:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return {}
    value = data[key]
    if not isinstance(value, Mapping):
        errors.append(f"{path}: must be a JSON object")
        return {}
    return value


def _string(data: Mapping[str, Any], key: str, path: str, errors: list[str]) -> str | None:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return None
    value = data[key]
    if not isinstance(value, str) or not value:
        errors.append(f"{path}: must be a non-empty string")
        return None
    return value


def _number(
    data: Mapping[str, Any], key: str, path: str, errors: list[str],
    *, minimum: float | None = None,
) -> float | None:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return None
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(f"{path}: must be a finite number")
        return None
    value = float(value)
    if not math.isfinite(value):
        errors.append(f"{path}: must be finite")
        return None
    if minimum is not None and value < minimum:
        errors.append(f"{path}: must be >= {minimum}")
        return None
    return value


def _integer(
    data: Mapping[str, Any], key: str, path: str, errors: list[str],
    *, minimum: int = 0,
) -> int | None:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return None
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int):
        errors.append(f"{path}: must be an integer")
        return None
    if value < minimum:
        errors.append(f"{path}: must be >= {minimum}")
        return None
    return value
