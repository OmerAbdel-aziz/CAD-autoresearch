"""Blade section interpolation and coordinate transforms.

Pure-Python geometry only.  FreeCAD is imported by the solid-construction
functions inside :mod:`cad_autoresearch.cad.blade`, not at module import time.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable

from ..config import FanConfig, StationConfig, interpolated_station
from .airfoil import AirfoilProfile, Point2D, generate_parametric_profile


@dataclass(frozen=True)
class Vector3:
    x: float
    y: float
    z: float

    def dot(self, other: "Vector3") -> float:
        return self.x * other.x + self.y * other.y + self.z * other.z

    def __add__(self, other: "Vector3") -> "Vector3":
        return Vector3(self.x + other.x, self.y + other.y, self.z + other.z)

    def __sub__(self, other: "Vector3") -> "Vector3":
        return Vector3(self.x - other.x, self.y - other.y, self.z - other.z)

    def scale(self, factor: float) -> "Vector3":
        return Vector3(self.x * factor, self.y * factor, self.z * factor)

    def norm(self) -> float:
        return math.sqrt(self.dot(self))


@dataclass(frozen=True)
class BladeSection:
    station: StationConfig
    profile: AirfoilProfile
    points: tuple[Vector3, ...]
    radial_axis: Vector3
    chord_axis: Vector3
    thickness_axis: Vector3

    @property
    def max_radius_mm(self) -> float:
        return max(math.hypot(p.x, p.y) for p in self.points)

    @property
    def min_tangential_mm(self) -> float:
        return min(_tangential(p, self.radial_axis) for p in self.points)

    @property
    def max_tangential_mm(self) -> float:
        return max(_tangential(p, self.radial_axis) for p in self.points)


def section_basis(azimuth_deg: float, pitch_deg: float) -> tuple[Vector3, Vector3, Vector3]:
    """Return ``(radial, chord, thickness)`` unit vectors.

    The rotor axis is +Z and the rotor plane is XY.  At azimuth 0 the radial
    direction is +X and the tangential direction is +Y.  Pitch is measured
    from the rotor plane: at 0 degrees the chord is tangential; at 90 degrees
    it would be axial.
    """

    phi = math.radians(azimuth_deg)
    beta = math.radians(pitch_deg)
    radial = Vector3(math.cos(phi), math.sin(phi), 0.0)
    tangential = Vector3(-math.sin(phi), math.cos(phi), 0.0)
    axial = Vector3(0.0, 0.0, 1.0)
    chord = tangential.scale(math.cos(beta)) + axial.scale(math.sin(beta))
    thickness = tangential.scale(-math.sin(beta)) + axial.scale(math.cos(beta))
    return radial, chord, thickness


def transform_profile_point(
    point: Point2D,
    *,
    radius_mm: float,
    chord_mm: float,
    azimuth_deg: float,
    pitch_deg: float,
    pitch_axis_fraction: float,
) -> Vector3:
    """Map a 2D airfoil point into the global rotor frame."""

    radial, chord_axis, thickness_axis = section_basis(azimuth_deg, pitch_deg)
    chord_offset = point.x - pitch_axis_fraction * chord_mm
    return (
        radial.scale(radius_mm)
        + chord_axis.scale(chord_offset)
        + thickness_axis.scale(point.y)
    )


def build_section(
    config: FanConfig,
    station: StationConfig,
    azimuth_deg: float,
) -> BladeSection:
    """Generate and transform one airfoil section."""

    profile = generate_parametric_profile(
        config.airfoil.max_camber,
        config.airfoil.camber_position,
        config.airfoil.max_thickness,
        station.chord_mm,
        n_points=config.airfoil.points_per_surface,
        close_trailing_edge=config.airfoil.close_trailing_edge,
        designation=config.airfoil.designation,
    )
    radial, chord_axis, thickness_axis = section_basis(azimuth_deg, station.pitch_deg)
    points = tuple(
        transform_profile_point(
            point,
            radius_mm=station.radius_mm,
            chord_mm=station.chord_mm,
            azimuth_deg=azimuth_deg,
            pitch_deg=station.pitch_deg,
            pitch_axis_fraction=config.blade.pitch_axis_fraction,
        )
        for point in profile.outline
    )
    return BladeSection(
        station=station,
        profile=profile,
        points=points,
        radial_axis=radial,
        chord_axis=chord_axis,
        thickness_axis=thickness_axis,
    )


def build_blade_sections(
    config: FanConfig,
    azimuth_deg: float,
    *,
    include_root_embed: bool = True,
) -> tuple[BladeSection, ...]:
    """Build the five design sections plus an optional embedded root section."""

    stations = list(config.blade.stations)
    if include_root_embed and config.blade.root_embed_mm > 0.0:
        root = stations[0]
        embedded = StationConfig(
            fraction=0.0,
            radius_mm=config.blade.root_radius_mm - config.blade.root_embed_mm,
            chord_mm=root.chord_mm,
            pitch_deg=root.pitch_deg,
        )
        stations.insert(0, embedded)
    return tuple(build_section(config, station, azimuth_deg) for station in stations)


def blade_azimuths(blade_count: int, start_deg: float = 0.0) -> tuple[float, ...]:
    if blade_count < 2:
        raise ValueError("blade_count must be at least 2")
    return tuple(start_deg + 360.0 * i / blade_count for i in range(blade_count))


def blade_envelope_radius_mm(config: FanConfig) -> float:
    """Maximum cylindrical radius of any blade section at azimuth 0.

    Because a planar section at radial station r is tangent to the cylinder of
    radius r, chordwise offsets increase the cylindrical radius slightly.  This
    reports the actual envelope rather than the nominal tip-station radius.
    """

    sections = build_blade_sections(config, azimuth_deg=0.0)
    return max(section.max_radius_mm for section in sections)


def root_tangential_gap_mm(config: FanConfig) -> float:
    """Minimum gap between adjacent root sections at the root station."""

    root = config.blade.stations[0]
    section = build_section(config, root, azimuth_deg=0.0)
    occupied = section.max_tangential_mm - section.min_tangential_mm
    arc_spacing = 2.0 * math.pi * root.radius_mm / config.rotor.blade_count
    return arc_spacing - occupied


def interpolate_design_stations(
    config: FanConfig,
    fractions: Iterable[float],
) -> tuple[StationConfig, ...]:
    """Convenience wrapper around linear root-to-tip interpolation."""

    return tuple(
        interpolated_station(
            fraction,
            config.blade.root_radius_mm,
            config.blade.tip_radius_mm,
            config.blade.root_chord_mm,
            config.blade.tip_chord_mm,
            config.blade.root_pitch_deg,
            config.blade.tip_pitch_deg,
        )
        for fraction in fractions
    )


def min_designed_section_thickness_mm(config: FanConfig) -> float:
    return min(
        config.airfoil.max_thickness * station.chord_mm
        for station in config.blade.stations
    )


def _tangential(point: Vector3, radial_axis: Vector3) -> float:
    # Tangential direction for the section's azimuth is +Z x radial.
    tangential = Vector3(-radial_axis.y, radial_axis.x, 0.0)
    return point.dot(tangential)


class BladeConstructionError(RuntimeError):
    """Raised when a blade cannot be converted into a valid FreeCAD solid."""


def make_blade_solid(config: FanConfig, azimuth_deg: float):
    """Loft one blade from the design sections.

    The five design stations plus the embedded root section are converted to
    closed polygonal wires with identical vertex ordering.  FreeCAD is imported
    lazily so this module remains usable without a CAD engine.
    """

    try:
        import FreeCAD  # type: ignore
        import Part  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on environment
        raise BladeConstructionError(
            "FreeCAD Python modules are required to build blade solids"
        ) from exc

    sections = build_blade_sections(config, azimuth_deg)
    wires = []
    for idx, section in enumerate(sections):
        points = [FreeCAD.Vector(p.x, p.y, p.z) for p in section.points]
        points.append(points[0])
        try:
            wire = Part.makePolygon(points)
        except Exception as exc:
            raise BladeConstructionError(
                f"failed to create wire for section {idx} "
                f"(r={section.station.radius_mm:.3f} mm, "
                f"chord={section.station.chord_mm:.3f} mm): {exc}"
            ) from exc
        if not wire.isValid():
            raise BladeConstructionError(
                f"invalid wire for section {idx} "
                f"(r={section.station.radius_mm:.3f} mm)"
            )
        wires.append(wire)

    attempts = (
        {"solid": True, "ruled": False, "closed": False, "maxDegree": 3},
        {"solid": True, "ruled": True, "closed": False},
    )
    errors: list[str] = []
    for kwargs in attempts:
        try:
            shape = Part.makeLoft(wires, **kwargs)
        except Exception as exc:
            errors.append(f"makeLoft({kwargs}): {exc}")
            continue
        if shape.isValid() and float(shape.Volume) > 0.0 and len(shape.Solids) == 1:
            return shape
        errors.append(
            f"makeLoft({kwargs}) produced invalid result: "
            f"valid={shape.isValid()}, volume={float(shape.Volume)}, "
            f"solids={len(shape.Solids)}"
        )

    station_summary = ", ".join(
        f"r={s.station.radius_mm:.3f}/c={s.station.chord_mm:.3f}/"
        f"p={s.station.pitch_deg:.3f}"
        for s in sections
    )
    raise BladeConstructionError(
        "blade loft failed for stations [" + station_summary + "]: " + " | ".join(errors)
    )
