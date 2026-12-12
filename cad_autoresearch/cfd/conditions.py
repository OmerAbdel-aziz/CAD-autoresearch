"""Documented operating conditions for full-fan CFD (pure Python)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any, Mapping

from ..config import FanConfig


class CfdConfigError(ValueError):
    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__(
            "Invalid CFD configuration:\n" + "\n".join(f"  - {e}" for e in self.errors)
        )


@dataclass(frozen=True)
class CfdConditions:
    schema_version: str
    baseline_config: str
    temperature_c: float
    air_density_kg_m3: float
    nu_m2_s: float
    solver: str
    rotating_zone: str
    max_iterations: int
    residual_target: float
    coarse_cells: int
    fine_cells: int
    mesh_tolerance: float
    inlet_velocities_m_s: tuple[float, ...]
    off_design_rpm: float
    fan_law_tolerance: float
    raw: dict[str, Any]


@dataclass(frozen=True)
class OperatingPoint:
    rpm: float
    velocity_m_s: float


def load_cfd_conditions(path: str | Path) -> CfdConditions:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CfdConfigError([f"cannot read {path}: {exc}"]) from exc
    except json.JSONDecodeError as exc:
        raise CfdConfigError([f"{path}: invalid JSON: {exc.msg}"]) from exc
    return parse_cfd_conditions(data)


def parse_cfd_conditions(data: Any) -> CfdConditions:
    if not isinstance(data, Mapping):
        raise CfdConfigError(["root must be a JSON object"])
    errors: list[str] = []

    schema = _string(data, "schema_version", "schema_version", errors)
    baseline = _string(data, "baseline_config", "baseline_config", errors)
    if schema is not None and schema != "cfd-conditions-v1":
        errors.append("schema_version: only 'cfd-conditions-v1' is supported")

    air = _mapping(data, "air", "air", errors)
    temperature = _number(air, "temperature_c", "air.temperature_c", errors)
    density = _number(air, "density_kg_m3", "air.density_kg_m3", errors, minimum=0.0)
    nu = _number(air, "kinematic_viscosity_m2_s", "air.kinematic_viscosity_m2_s",
                 errors, minimum=0.0)
    if density is not None and density <= 0.0:
        errors.append("air.density_kg_m3: must be > 0")
    if nu is not None and nu <= 0.0:
        errors.append("air.kinematic_viscosity_m2_s: must be > 0")

    solver = _mapping(data, "solver", "solver", errors)
    solver_name = _string(solver, "name", "solver.name", errors)
    rotating = _string(solver, "rotating_zone", "solver.rotating_zone", errors)
    if rotating is not None and rotating not in {"MRF", "sliding"}:
        errors.append("solver.rotating_zone: only 'MRF' or 'sliding' supported")
    iterations = _integer(solver, "max_iterations", "solver.max_iterations", errors, minimum=1)
    residual = _number(solver, "residual_target", "solver.residual_target",
                       errors, minimum=0.0)

    mesh = _mapping(data, "mesh", "mesh", errors)
    coarse = _integer(mesh, "coarse_cells", "mesh.coarse_cells", errors, minimum=1)
    fine = _integer(mesh, "fine_cells", "mesh.fine_cells", errors, minimum=1)
    tolerance = _number(mesh, "comparison_tolerance", "mesh.comparison_tolerance",
                        errors, minimum=0.0)
    if None not in (coarse, fine) and fine <= coarse:
        errors.append("mesh.fine_cells: must be greater than coarse_cells")

    operating = _mapping(data, "operating", "operating", errors)
    velocities_raw = operating.get("inlet_velocities_m_s")
    velocities: tuple[float, ...] = ()
    if not isinstance(velocities_raw, list) or not velocities_raw:
        errors.append("operating.inlet_velocities_m_s: must be a non-empty list")
    else:
        values: list[float] = []
        for index, value in enumerate(velocities_raw):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors.append(f"operating.inlet_velocities_m_s[{index}]: must be a number")
                continue
            value = float(value)
            if not math.isfinite(value) or value <= 0.0:
                errors.append(f"operating.inlet_velocities_m_s[{index}]: must be > 0")
                continue
            values.append(value)
        if any(b <= a for a, b in zip(values, values[1:])):
            errors.append("operating.inlet_velocities_m_s: values must strictly increase")
        velocities = tuple(values)

    validation = _mapping(data, "validation", "validation", errors)
    off_design = _number(validation, "off_design_rpm", "validation.off_design_rpm",
                         errors, minimum=0.0)
    fan_law = _number(validation, "fan_law_tolerance", "validation.fan_law_tolerance",
                      errors, minimum=0.0)

    if errors:
        raise CfdConfigError(errors)
    assert None not in (
        schema, baseline, temperature, density, nu, solver_name, rotating,
        iterations, residual, coarse, fine, tolerance, off_design, fan_law,
    )
    return CfdConditions(
        schema_version=schema,
        baseline_config=baseline,
        temperature_c=temperature,
        air_density_kg_m3=density,
        nu_m2_s=nu,
        solver=solver_name,
        rotating_zone=rotating,
        max_iterations=iterations,
        residual_target=residual,
        coarse_cells=coarse,
        fine_cells=fine,
        mesh_tolerance=tolerance,
        inlet_velocities_m_s=velocities,
        off_design_rpm=off_design,
        fan_law_tolerance=fan_law,
        raw=dict(data),
    )


def operating_points(
    config: FanConfig, conditions: CfdConditions
) -> tuple[OperatingPoint, ...]:
    return tuple(
        OperatingPoint(rpm=config.operating.rpm, velocity_m_s=velocity)
        for velocity in conditions.inlet_velocities_m_s
    )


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
