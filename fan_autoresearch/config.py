"""Parameter loading and validation for the fan CAD generator.

The JSON file is the single source of truth for a design.  This module is
FreeCAD-free and uses only the standard library so it can be tested anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import copy
import json
import math
from pathlib import Path
from typing import Any, Mapping


class ConfigError(ValueError):
    """Raised when a design configuration is missing or inconsistent."""

    def __init__(self, errors: list[str]):
        self.errors = list(errors)
        super().__init__(
            "Invalid fan configuration:\n" + "\n".join(f"  - {e}" for e in self.errors)
        )


@dataclass(frozen=True)
class AirfoilConfig:
    designation: str
    max_camber: float
    camber_position: float
    max_thickness: float
    points_per_surface: int
    close_trailing_edge: bool


@dataclass(frozen=True)
class StationConfig:
    fraction: float
    radius_mm: float
    chord_mm: float
    pitch_deg: float


@dataclass(frozen=True)
class BladeConfig:
    root_radius_mm: float
    tip_radius_mm: float
    root_chord_mm: float
    tip_chord_mm: float
    root_pitch_deg: float
    tip_pitch_deg: float
    root_embed_mm: float
    pitch_axis_fraction: float
    stations: tuple[StationConfig, ...]


@dataclass(frozen=True)
class RotorConfig:
    diameter_mm: float
    hub_diameter_mm: float
    hub_height_mm: float
    blade_count: int


@dataclass(frozen=True)
class HousingConfig:
    frame_width_mm: float
    frame_height_mm: float
    frame_depth_mm: float
    duct_diameter_mm: float


@dataclass(frozen=True)
class OperatingConfig:
    rpm: float
    supply_voltage_v: float


@dataclass(frozen=True)
class ValidationConfig:
    tolerance_mm: float
    min_blade_thickness_mm: float
    nominal_tip_clearance_mm: float
    min_wall_thickness_mm: float


@dataclass(frozen=True)
class ExportConfig:
    stl_linear_deflection_mm: float
    stl_angular_deflection_rad: float
    preview_size_px: tuple[int, int]


@dataclass(frozen=True)
class FanConfig:
    schema_version: str
    name: str
    revision: str
    units: str
    airfoil: AirfoilConfig
    blade: BladeConfig
    rotor: RotorConfig
    housing: HousingConfig
    operating: OperatingConfig
    validation: ValidationConfig
    export: ExportConfig
    raw: dict[str, Any] = field(compare=False, repr=False)

    @property
    def hub_radius_mm(self) -> float:
        return self.rotor.hub_diameter_mm / 2.0

    @property
    def duct_radius_mm(self) -> float:
        return self.housing.duct_diameter_mm / 2.0

    @property
    def nominal_tip_clearance_mm(self) -> float:
        return (self.housing.duct_diameter_mm - self.rotor.diameter_mm) / 2.0

    @property
    def root_station(self) -> StationConfig:
        return self.blade.stations[0]

    @property
    def tip_station(self) -> StationConfig:
        return self.blade.stations[-1]


def load_config(path: str | Path) -> FanConfig:
    """Read and validate a JSON design file."""

    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigError([f"cannot read {path}: {exc}"]) from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError([f"{path}: invalid JSON at line {exc.lineno}: {exc.msg}"]) from exc
    return parse_config(data)


def parse_config(data: Any) -> FanConfig:
    """Validate a parsed JSON object and return a typed configuration."""

    if not isinstance(data, Mapping):
        raise ConfigError(["configuration root must be a JSON object"])

    errors: list[str] = []

    schema_version = _string(data, "schema_version", "schema_version", errors)
    name = _string(data, "name", "name", errors)
    revision = _string(data, "revision", "revision", errors)
    units = _string(data, "units", "units", errors)
    if units and units != "mm":
        errors.append("units: only 'mm' is supported")

    operating = _mapping(data, "operating", "operating", errors)
    rpm = _number(operating, "rpm", "operating.rpm", errors, minimum=0.0, inclusive=False)
    voltage = _number(
        operating,
        "supply_voltage_v",
        "operating.supply_voltage_v",
        errors,
        minimum=0.0,
        inclusive=False,
    )

    airfoil = _mapping(data, "airfoil", "airfoil", errors)
    designation = _string(airfoil, "designation", "airfoil.designation", errors)
    max_camber = _number(
        airfoil, "max_camber", "airfoil.max_camber", errors, minimum=0.0, maximum=0.09
    )
    camber_position = _number(
        airfoil,
        "camber_position",
        "airfoil.camber_position",
        errors,
        minimum=0.0,
        maximum=0.9,
    )
    max_thickness = _number(
        airfoil,
        "max_thickness",
        "airfoil.max_thickness",
        errors,
        minimum=0.01,
        maximum=0.40,
    )
    points_per_surface = _integer(
        airfoil,
        "points_per_surface",
        "airfoil.points_per_surface",
        errors,
        minimum=11,
        maximum=1001,
    )
    close_trailing_edge = _boolean(
        airfoil,
        "close_trailing_edge",
        "airfoil.close_trailing_edge",
        errors,
    )

    blade = _mapping(data, "blade", "blade", errors)
    root_radius = _number(
        blade, "root_radius_mm", "blade.root_radius_mm", errors, minimum=0.0, inclusive=False
    )
    tip_radius = _number(
        blade, "tip_radius_mm", "blade.tip_radius_mm", errors, minimum=0.0, inclusive=False
    )
    root_chord = _number(
        blade, "root_chord_mm", "blade.root_chord_mm", errors, minimum=0.0, inclusive=False
    )
    tip_chord = _number(
        blade, "tip_chord_mm", "blade.tip_chord_mm", errors, minimum=0.0, inclusive=False
    )
    root_pitch = _number(
        blade, "root_pitch_deg", "blade.root_pitch_deg", errors, minimum=0.0, maximum=90.0
    )
    tip_pitch = _number(
        blade, "tip_pitch_deg", "blade.tip_pitch_deg", errors, minimum=0.0, maximum=90.0
    )
    root_embed = _number(
        blade, "root_embed_mm", "blade.root_embed_mm", errors, minimum=0.0
    )
    pitch_axis_fraction = _number(
        blade,
        "pitch_axis_fraction",
        "blade.pitch_axis_fraction",
        errors,
        minimum=0.0,
        maximum=1.0,
    )
    station_fractions_raw = _number_list(
        blade, "station_fractions", "blade.station_fractions", errors
    )
    stations_raw = _object_list(blade, "stations", "blade.stations", errors)

    rotor = _mapping(data, "rotor", "rotor", errors)
    rotor_diameter = _number(
        rotor, "diameter_mm", "rotor.diameter_mm", errors, minimum=0.0, inclusive=False
    )
    hub_diameter = _number(
        rotor, "hub_diameter_mm", "rotor.hub_diameter_mm", errors, minimum=0.0, inclusive=False
    )
    hub_height = _number(
        rotor, "hub_height_mm", "rotor.hub_height_mm", errors, minimum=0.0, inclusive=False
    )
    blade_count = _integer(
        rotor, "blade_count", "rotor.blade_count", errors, minimum=2, maximum=24
    )

    housing = _mapping(data, "housing", "housing", errors)
    frame_width = _number(
        housing,
        "frame_width_mm",
        "housing.frame_width_mm",
        errors,
        minimum=0.0,
        inclusive=False,
    )
    frame_height = _number(
        housing,
        "frame_height_mm",
        "housing.frame_height_mm",
        errors,
        minimum=0.0,
        inclusive=False,
    )
    frame_depth = _number(
        housing,
        "frame_depth_mm",
        "housing.frame_depth_mm",
        errors,
        minimum=0.0,
        inclusive=False,
    )
    duct_diameter = _number(
        housing,
        "duct_diameter_mm",
        "housing.duct_diameter_mm",
        errors,
        minimum=0.0,
        inclusive=False,
    )

    validation = _mapping(data, "validation", "validation", errors)
    tolerance = _number(
        validation, "tolerance_mm", "validation.tolerance_mm", errors, minimum=0.0, inclusive=False
    )
    min_thickness = _number(
        validation,
        "min_blade_thickness_mm",
        "validation.min_blade_thickness_mm",
        errors,
        minimum=0.0,
        inclusive=False,
    )
    nominal_clearance = _number(
        validation,
        "nominal_tip_clearance_mm",
        "validation.nominal_tip_clearance_mm",
        errors,
        minimum=0.0,
    )
    min_wall = _number(
        validation,
        "min_wall_thickness_mm",
        "validation.min_wall_thickness_mm",
        errors,
        minimum=0.0,
    )

    export = _mapping(data, "export", "export", errors)
    stl_linear = _number(
        export,
        "stl_linear_deflection_mm",
        "export.stl_linear_deflection_mm",
        errors,
        minimum=0.0,
        inclusive=False,
    )
    stl_angular = _number(
        export,
        "stl_angular_deflection_rad",
        "export.stl_angular_deflection_rad",
        errors,
        minimum=0.0,
        inclusive=False,
    )
    preview_raw = export.get("preview_size_px")
    preview_size: tuple[int, int] | None = None
    if not isinstance(preview_raw, list) or len(preview_raw) != 2:
        errors.append("export.preview_size_px: must be a two-element list")
    elif any(not isinstance(v, int) or isinstance(v, bool) or v <= 0 for v in preview_raw):
        errors.append("export.preview_size_px: values must be positive integers")
    else:
        preview_size = (preview_raw[0], preview_raw[1])

    if station_fractions_raw is not None and stations_raw is not None:
        if len(station_fractions_raw) != len(stations_raw):
            errors.append(
                "blade.stations: length must match blade.station_fractions "
                f"({len(stations_raw)} != {len(station_fractions_raw)})"
            )

    # Designation must agree with the explicit airfoil parameters.
    if designation is not None:
        if len(designation) != 4 or not designation.isdigit():
            errors.append("airfoil.designation: must be four digits, e.g. '4412'")
        else:
            m = int(designation[0]) / 100.0
            p = int(designation[1]) / 10.0
            t = int(designation[2:]) / 100.0
            for label, actual, declared in (
                ("max_camber", m, max_camber),
                ("camber_position", p, camber_position),
                ("max_thickness", t, max_thickness),
            ):
                if declared is not None and not _close(actual, declared, 1e-9):
                    errors.append(
                        f"airfoil.{label}: {declared} does not match NACA {designation} "
                        f"value {actual}"
                    )

    if errors:
        raise ConfigError(errors)

    # At this point all required values are present and typed.
    assert (
        schema_version is not None
        and name is not None
        and revision is not None
        and units is not None
        and rpm is not None
        and voltage is not None
        and designation is not None
        and max_camber is not None
        and camber_position is not None
        and max_thickness is not None
        and points_per_surface is not None
        and close_trailing_edge is not None
        and root_radius is not None
        and tip_radius is not None
        and root_chord is not None
        and tip_chord is not None
        and root_pitch is not None
        and tip_pitch is not None
        and root_embed is not None
        and pitch_axis_fraction is not None
        and station_fractions_raw is not None
        and stations_raw is not None
        and rotor_diameter is not None
        and hub_diameter is not None
        and hub_height is not None
        and blade_count is not None
        and frame_width is not None
        and frame_height is not None
        and frame_depth is not None
        and duct_diameter is not None
        and tolerance is not None
        and min_thickness is not None
        and nominal_clearance is not None
        and min_wall is not None
        and stl_linear is not None
        and stl_angular is not None
        and preview_size is not None
    )

    # --- station validation -------------------------------------------------
    if station_fractions_raw[0] != 0.0 or station_fractions_raw[-1] != 1.0:
        errors.append("blade.station_fractions: first value must be 0.0 and last must be 1.0")
    if any(b <= a for a, b in zip(station_fractions_raw, station_fractions_raw[1:])):
        errors.append("blade.station_fractions: values must be strictly increasing")
    if any(f < 0.0 or f > 1.0 for f in station_fractions_raw):
        errors.append("blade.station_fractions: values must lie in [0, 1]")

    stations: list[StationConfig] = []
    for idx, entry in enumerate(stations_raw):
        path = f"blade.stations[{idx}]"
        fraction = _number(entry, "fraction", f"{path}.fraction", errors, minimum=0.0, maximum=1.0)
        radius = _number(entry, "radius_mm", f"{path}.radius_mm", errors, minimum=0.0, inclusive=False)
        chord = _number(entry, "chord_mm", f"{path}.chord_mm", errors, minimum=0.0, inclusive=False)
        pitch = _number(entry, "pitch_deg", f"{path}.pitch_deg", errors, minimum=0.0, maximum=90.0)
        if None not in (fraction, radius, chord, pitch):
            stations.append(StationConfig(fraction, radius, chord, pitch))

    if len(stations) == len(stations_raw):
        for idx, (station, fraction) in enumerate(zip(stations, station_fractions_raw)):
            if not _close(station.fraction, fraction, 1e-12):
                errors.append(
                    f"blade.stations[{idx}].fraction: {station.fraction} does not match "
                    f"station_fractions[{idx}]={fraction}"
                )
            expected_radius = linear_interpolate(root_radius, tip_radius, fraction)
            expected_chord = linear_interpolate(root_chord, tip_chord, fraction)
            expected_pitch = linear_interpolate(root_pitch, tip_pitch, fraction)
            for label, actual, expected in (
                ("radius_mm", station.radius_mm, expected_radius),
                ("chord_mm", station.chord_mm, expected_chord),
                ("pitch_deg", station.pitch_deg, expected_pitch),
            ):
                if not _close(actual, expected, 1e-6):
                    errors.append(
                        f"blade.stations[{idx}].{label}: {actual} is not the linear "
                        f"interpolation value {expected:.12g}"
                    )
        if stations:
            if not _close(stations[0].radius_mm, root_radius, 1e-6):
                errors.append("blade.root_radius_mm does not match first station radius")
            if not _close(stations[-1].radius_mm, tip_radius, 1e-6):
                errors.append("blade.tip_radius_mm does not match last station radius")
            if not _close(stations[0].chord_mm, root_chord, 1e-6):
                errors.append("blade.root_chord_mm does not match first station chord")
            if not _close(stations[-1].chord_mm, tip_chord, 1e-6):
                errors.append("blade.tip_chord_mm does not match last station chord")
            if not _close(stations[0].pitch_deg, root_pitch, 1e-6):
                errors.append("blade.root_pitch_deg does not match first station pitch")
            if not _close(stations[-1].pitch_deg, tip_pitch, 1e-6):
                errors.append("blade.tip_pitch_deg does not match last station pitch")
            for idx in range(1, len(stations)):
                if stations[idx].radius_mm <= stations[idx - 1].radius_mm:
                    errors.append(
                        f"blade.stations[{idx}].radius_mm: radii must be strictly increasing"
                    )
    if root_embed >= root_radius:
        errors.append("blade.root_embed_mm: must be smaller than root_radius_mm")

    # --- dimensional consistency -------------------------------------------
    if not _close(rotor_diameter, 2.0 * tip_radius, 1e-6):
        errors.append(
            "rotor.diameter_mm: must equal 2 * blade.tip_radius_mm "
            f"({rotor_diameter} != {2.0 * tip_radius})"
        )
    if not _close(hub_diameter, 2.0 * root_radius, 1e-6):
        errors.append(
            "rotor.hub_diameter_mm: must equal 2 * blade.root_radius_mm "
            f"({hub_diameter} != {2.0 * root_radius})"
        )
    if rotor_diameter >= duct_diameter:
        errors.append("rotor.diameter_mm: must be smaller than housing.duct_diameter_mm")
    if duct_diameter >= min(frame_width, frame_height):
        errors.append(
            "housing.duct_diameter_mm: must be smaller than both frame width and height"
        )
    wall = (min(frame_width, frame_height) - duct_diameter) / 2.0
    if wall < min_wall - 1e-12:
        errors.append(
            f"housing: wall thickness {wall:.6g} mm is below minimum {min_wall:.6g} mm"
        )
    tip_clearance = (duct_diameter - rotor_diameter) / 2.0
    if tip_clearance < nominal_clearance - tolerance:
        errors.append(
            f"housing: nominal tip clearance {tip_clearance:.6g} mm is below "
            f"required {nominal_clearance:.6g} mm"
        )
    if hub_height > frame_depth - 1.0:
        errors.append(
            "rotor.hub_height_mm: must leave at least 0.5 mm axial clearance to each "
            "housing face"
        )
    if root_pitch >= 90.0 or tip_pitch >= 90.0:
        errors.append("blade pitch must be less than 90 degrees")

    # Minimum designed section thickness and root spacing.
    if stations:
        min_designed = min(max_thickness * st.chord_mm for st in stations)
        if min_designed < min_thickness - 1e-12:
            errors.append(
                f"blade: minimum designed section thickness {min_designed:.6g} mm is "
                f"below required {min_thickness:.6g} mm"
            )
        root = stations[0]
        arc_spacing = 2.0 * math.pi * root.radius_mm / blade_count
        root_tangential = root.chord_mm * math.cos(math.radians(root.pitch_deg))
        root_thickness = (
            max_thickness * root.chord_mm * math.sin(math.radians(root.pitch_deg))
        )
        root_gap = arc_spacing - root_tangential - root_thickness
        if root_gap <= 0.0:
            errors.append(
                "blade: root sections overlap adjacent blades or leave no gap "
                f"(estimated gap {root_gap:.6g} mm)"
            )
        # Axial extent of the root section, centered on z=0.
        axial_half_extent = 0.5 * (
            root.chord_mm * math.sin(math.radians(root.pitch_deg))
            + max_thickness * root.chord_mm * math.cos(math.radians(root.pitch_deg))
        )
        if axial_half_extent > frame_depth / 2.0 - 0.5:
            errors.append(
                "blade: root section axial extent leaves less than 0.5 mm clearance "
                f"to the housing face (half extent {axial_half_extent:.6g} mm)"
            )

    if errors:
        raise ConfigError(errors)

    return FanConfig(
        schema_version=schema_version,
        name=name,
        revision=revision,
        units=units,
        airfoil=AirfoilConfig(
            designation=designation,
            max_camber=max_camber,
            camber_position=camber_position,
            max_thickness=max_thickness,
            points_per_surface=points_per_surface,
            close_trailing_edge=close_trailing_edge,
        ),
        blade=BladeConfig(
            root_radius_mm=root_radius,
            tip_radius_mm=tip_radius,
            root_chord_mm=root_chord,
            tip_chord_mm=tip_chord,
            root_pitch_deg=root_pitch,
            tip_pitch_deg=tip_pitch,
            root_embed_mm=root_embed,
            pitch_axis_fraction=pitch_axis_fraction,
            stations=tuple(stations),
        ),
        rotor=RotorConfig(
            diameter_mm=rotor_diameter,
            hub_diameter_mm=hub_diameter,
            hub_height_mm=hub_height,
            blade_count=blade_count,
        ),
        housing=HousingConfig(
            frame_width_mm=frame_width,
            frame_height_mm=frame_height,
            frame_depth_mm=frame_depth,
            duct_diameter_mm=duct_diameter,
        ),
        operating=OperatingConfig(rpm=rpm, supply_voltage_v=voltage),
        validation=ValidationConfig(
            tolerance_mm=tolerance,
            min_blade_thickness_mm=min_thickness,
            nominal_tip_clearance_mm=nominal_clearance,
            min_wall_thickness_mm=min_wall,
        ),
        export=ExportConfig(
            stl_linear_deflection_mm=stl_linear,
            stl_angular_deflection_rad=stl_angular,
            preview_size_px=preview_size,
        ),
        raw=copy.deepcopy(dict(data)),
    )


def config_to_dict(config: FanConfig) -> dict[str, Any]:
    """Return a deep copy of the original JSON-compatible configuration."""

    return copy.deepcopy(config.raw)


def linear_interpolate(root: float, tip: float, fraction: float) -> float:
    """Linear interpolation from root (0.0) to tip (1.0)."""

    return root + (tip - root) * fraction


def interpolated_station(
    fraction: float,
    root_radius_mm: float,
    tip_radius_mm: float,
    root_chord_mm: float,
    tip_chord_mm: float,
    root_pitch_deg: float,
    tip_pitch_deg: float,
) -> StationConfig:
    """Build the station implied by linear root-to-tip interpolation."""

    return StationConfig(
        fraction=fraction,
        radius_mm=linear_interpolate(root_radius_mm, tip_radius_mm, fraction),
        chord_mm=linear_interpolate(root_chord_mm, tip_chord_mm, fraction),
        pitch_deg=linear_interpolate(root_pitch_deg, tip_pitch_deg, fraction),
    )


def _close(a: float, b: float, tolerance: float) -> bool:
    return abs(a - b) <= tolerance


def _mapping(
    data: Mapping[str, Any],
    key: str,
    path: str,
    errors: list[str],
) -> Mapping[str, Any]:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return {}
    value = data[key]
    if not isinstance(value, Mapping):
        errors.append(f"{path}: must be a JSON object")
        return {}
    return value


def _string(
    data: Mapping[str, Any],
    key: str,
    path: str,
    errors: list[str],
) -> str | None:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return None
    value = data[key]
    if not isinstance(value, str) or not value:
        errors.append(f"{path}: must be a non-empty string")
        return None
    return value


def _number(
    data: Mapping[str, Any],
    key: str,
    path: str,
    errors: list[str],
    *,
    minimum: float | None = None,
    maximum: float | None = None,
    inclusive: bool = True,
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
    if minimum is not None:
        if inclusive and value < minimum:
            errors.append(f"{path}: must be >= {minimum}")
        elif not inclusive and value <= minimum:
            errors.append(f"{path}: must be > {minimum}")
    if maximum is not None:
        if inclusive and value > maximum:
            errors.append(f"{path}: must be <= {maximum}")
        elif not inclusive and value >= maximum:
            errors.append(f"{path}: must be < {maximum}")
    return value


def _integer(
    data: Mapping[str, Any],
    key: str,
    path: str,
    errors: list[str],
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int | None:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return None
    value = data[key]
    if isinstance(value, bool) or not isinstance(value, int):
        errors.append(f"{path}: must be an integer")
        return None
    if minimum is not None and value < minimum:
        errors.append(f"{path}: must be >= {minimum}")
    if maximum is not None and value > maximum:
        errors.append(f"{path}: must be <= {maximum}")
    return value


def _boolean(
    data: Mapping[str, Any],
    key: str,
    path: str,
    errors: list[str],
) -> bool | None:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return None
    value = data[key]
    if not isinstance(value, bool):
        errors.append(f"{path}: must be true or false")
        return None
    return value


def _number_list(
    data: Mapping[str, Any],
    key: str,
    path: str,
    errors: list[str],
) -> list[float] | None:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return None
    value = data[key]
    if not isinstance(value, list) or not value:
        errors.append(f"{path}: must be a non-empty list of numbers")
        return None
    result: list[float] = []
    for idx, item in enumerate(value):
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            errors.append(f"{path}[{idx}]: must be a finite number")
            return None
        item = float(item)
        if not math.isfinite(item):
            errors.append(f"{path}[{idx}]: must be finite")
            return None
        result.append(item)
    return result


def _object_list(
    data: Mapping[str, Any],
    key: str,
    path: str,
    errors: list[str],
) -> list[Mapping[str, Any]] | None:
    if key not in data:
        errors.append(f"{path}: required field is missing")
        return None
    value = data[key]
    if not isinstance(value, list) or not value:
        errors.append(f"{path}: must be a non-empty list of objects")
        return None
    result: list[Mapping[str, Any]] = []
    for idx, item in enumerate(value):
        if not isinstance(item, Mapping):
            errors.append(f"{path}[{idx}]: must be a JSON object")
            return None
        result.append(item)
    return result
