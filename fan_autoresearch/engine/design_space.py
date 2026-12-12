"""Machine-readable design space for the deterministic experiment engine.

This module is pure Python (standard library only).  The design-space JSON
declares bounds only; authoritative baseline values are read from the baseline
configuration so they cannot drift out of sync.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any, Mapping

from ..config import linear_interpolate


class DesignSpaceError(ValueError):
    """Raised when a design space is missing or inconsistent."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__(
            "Invalid design space:\n" + "\n".join(f"  - {e}" for e in self.errors)
        )


@dataclass(frozen=True)
class ParameterSpec:
    id: str
    path: str
    min: float
    max: float
    unit: str


@dataclass(frozen=True)
class DesignSpace:
    schema_version: str
    strategy: str
    baseline_config: Path
    fixed_parameters: dict[str, Any]
    parameters: tuple[ParameterSpec, ...]
    derived_fields: tuple[str, ...]


def load_design_space(path: str | Path) -> DesignSpace:
    """Read and validate a design-space JSON file."""

    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise DesignSpaceError([f"cannot read {path}: {exc}"]) from exc
    except json.JSONDecodeError as exc:
        raise DesignSpaceError(
            [f"{path}: invalid JSON at line {exc.lineno}: {exc.msg}"]
        ) from exc
    return parse_design_space(data, path.parent)


def parse_design_space(data: Any, base_dir: str | Path) -> DesignSpace:
    """Validate a parsed design space and resolve its baseline configuration."""

    base = Path(base_dir)
    if not isinstance(data, Mapping):
        raise DesignSpaceError(["configuration root must be a JSON object"])

    errors: list[str] = []
    schema_version = _string(data, "schema_version", "schema_version", errors)
    strategy = _string(data, "strategy", "strategy", errors)
    baseline_name = _string(data, "baseline_config", "baseline_config", errors)

    if schema_version is not None and schema_version != "design-space-v1":
        errors.append("schema_version: only 'design-space-v1' is supported")
    if strategy is not None and strategy != "ofat":
        errors.append("strategy: only 'ofat' is supported in M2")

    fixed = _mapping(data, "fixed_parameters", "fixed_parameters", errors)
    parameters_raw = data.get("parameters")
    if not isinstance(parameters_raw, list) or not parameters_raw:
        errors.append("parameters: must be a non-empty list")
        parameters_raw = []

    derived_raw = data.get("derived_fields")
    if not isinstance(derived_raw, list) or any(
        not isinstance(item, str) or not item for item in derived_raw
    ):
        errors.append("derived_fields: must be a list of non-empty strings")
        derived_raw = []

    parameters: list[ParameterSpec] = []
    seen_ids: set[str] = set()
    for index, entry in enumerate(parameters_raw):
        label = f"parameters[{index}]"
        if not isinstance(entry, Mapping):
            errors.append(f"{label}: must be a JSON object")
            continue
        param_id = _string(entry, "id", f"{label}.id", errors)
        param_path = _string(entry, "path", f"{label}.path", errors)
        unit = _string(entry, "unit", f"{label}.unit", errors)
        minimum = _number(entry, "min", f"{label}.min", errors)
        maximum = _number(entry, "max", f"{label}.max", errors)

        if param_id is not None:
            if param_id in seen_ids:
                errors.append(f"{label}.id: duplicate parameter id '{param_id}'")
            seen_ids.add(param_id)
        if param_id is not None and param_path is not None and param_id != param_path:
            errors.append(f"{label}.path: must equal id '{param_id}'")
        if unit is not None and unit not in {"fraction", "deg", "mm"}:
            errors.append(f"{label}.unit: unsupported unit '{unit}'")
        if minimum is not None and maximum is not None and minimum >= maximum:
            errors.append(f"{label}.min: must be strictly less than max")

        if None not in (param_id, param_path, minimum, maximum, unit):
            parameters.append(
                ParameterSpec(param_id, param_path, minimum, maximum, unit)
            )

    baseline_path = (base / baseline_name).resolve() if baseline_name else None
    baseline_data: Mapping[str, Any] = {}
    if baseline_path is not None:
        try:
            loaded = json.loads(baseline_path.read_text(encoding="utf-8"))
            if isinstance(loaded, Mapping):
                baseline_data = loaded
            else:
                errors.append("baseline_config: root must be a JSON object")
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"baseline_config: cannot load {baseline_path}: {exc}")

    for index, parameter in enumerate(parameters):
        try:
            value = _get_path(baseline_data, parameter.path)
        except KeyError:
            errors.append(
                f"parameters[{index}].path: baseline value '{parameter.path}' is missing"
            )
            continue
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            errors.append(f"parameters[{index}].path: baseline value must be a number")
            continue
        value = float(value)
        if not math.isfinite(value):
            errors.append(f"parameters[{index}].path: baseline value must be finite")
        elif not parameter.min <= value <= parameter.max:
            errors.append(
                f"parameters[{index}]: baseline value {value} for '{parameter.id}' "
                f"is outside bounds [{parameter.min}, {parameter.max}]"
            )

    if errors:
        raise DesignSpaceError(errors)

    assert schema_version is not None
    assert strategy is not None
    assert baseline_path is not None
    return DesignSpace(
        schema_version=schema_version,
        strategy=strategy,
        baseline_config=baseline_path,
        fixed_parameters=dict(fixed),
        parameters=tuple(parameters),
        derived_fields=tuple(derived_raw),
    )


def baseline_point(space: DesignSpace) -> dict[str, float]:
    """Return the seven authoritative values from the baseline configuration."""

    data = json.loads(space.baseline_config.read_text(encoding="utf-8"))
    return {parameter.id: _get_path(data, parameter.path) for parameter in space.parameters}


def mutate(
    point: Mapping[str, float], path: str, value: float
) -> dict[str, float]:
    """Return a copy of ``point`` with one authoritative value changed."""

    if path not in point:
        raise DesignSpaceError([f"mutate: unknown parameter path '{path}'"])
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise DesignSpaceError([f"mutate: value for '{path}' must be a finite number"])
    updated = dict(point)
    updated[path] = float(value)
    return updated


def validate_point(space: DesignSpace, point: Mapping[str, float]) -> None:
    """Check that a design point has exactly the expected bounded values."""

    errors: list[str] = []
    expected = {parameter.id for parameter in space.parameters}
    if set(point) != expected:
        errors.append(
            f"design point keys {sorted(point)} do not match parameters {sorted(expected)}"
        )
    for parameter in space.parameters:
        if parameter.id not in point:
            continue
        value = point[parameter.id]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            errors.append(f"{parameter.id}: value must be a finite number")
        elif not parameter.min <= value <= parameter.max:
            errors.append(
                f"{parameter.id}: {value} is outside bounds "
                f"[{parameter.min}, {parameter.max}]"
            )
    if errors:
        raise DesignSpaceError(errors)


def derive_designation(space: DesignSpace, point: Mapping[str, float]) -> str:
    """Return the legacy label for B0, or a continuous-parameter label."""

    baseline = baseline_point(space)
    airfoil_keys = (
        "airfoil.max_camber",
        "airfoil.camber_position",
        "airfoil.max_thickness",
    )
    if all(abs(point[key] - baseline[key]) <= 1e-12 for key in airfoil_keys):
        data = json.loads(space.baseline_config.read_text(encoding="utf-8"))
        return data["airfoil"]["designation"]
    camber = point["airfoil.max_camber"] * 100.0
    position = point["airfoil.camber_position"] * 100.0
    thickness = point["airfoil.max_thickness"] * 100.0
    return f"m{camber:.2f}-p{position:.2f}-t{thickness:.2f}"


def build_config(space: DesignSpace, point: Mapping[str, float]) -> dict[str, Any]:
    """Build a full validated fan configuration from an authoritative point."""

    validate_point(space, point)
    data = json.loads(space.baseline_config.read_text(encoding="utf-8"))
    for parameter in space.parameters:
        _set_path(data, parameter.path, point[parameter.id])

    data["airfoil"]["designation"] = derive_designation(space, point)

    blade = data["blade"]
    root_radius = blade["root_radius_mm"]
    tip_radius = blade["tip_radius_mm"]
    root_chord = blade["root_chord_mm"]
    tip_chord = blade["tip_chord_mm"]
    root_pitch = blade["root_pitch_deg"]
    tip_pitch = blade["tip_pitch_deg"]
    blade["stations"] = [
        {
            "fraction": fraction,
            "radius_mm": linear_interpolate(root_radius, tip_radius, fraction),
            "chord_mm": linear_interpolate(root_chord, tip_chord, fraction),
            "pitch_deg": linear_interpolate(root_pitch, tip_pitch, fraction),
        }
        for fraction in blade["station_fractions"]
    ]

    data["rotor"]["diameter_mm"] = 2.0 * tip_radius
    data["rotor"]["hub_diameter_mm"] = 2.0 * root_radius
    return data


def _set_path(data: dict[str, Any], dotted: str, value: Any) -> None:
    *parents, final = dotted.split(".")
    target: Any = data
    for part in parents:
        target = target[part]
    target[final] = value


def _get_path(data: Mapping[str, Any], dotted: str) -> Any:
    value: Any = data
    for part in dotted.split("."):
        if not isinstance(value, Mapping) or part not in value:
            raise KeyError(dotted)
        value = value[part]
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


def _number(data: Mapping[str, Any], key: str, path: str, errors: list[str]) -> float | None:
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
    return value


def _mapping(data: Mapping[str, Any], key: str, path: str, errors: list[str]) -> Mapping[str, Any]:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return {}
    value = data[key]
    if not isinstance(value, Mapping):
        errors.append(f"{path}: must be a JSON object")
        return {}
    return value
