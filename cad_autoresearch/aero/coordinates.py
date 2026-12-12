"""Write XFOIL .dat coordinate files from M2 fan configurations."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from ..cad.airfoil import generate_parametric_profile
from ..config import FanConfig
from .conditions import AeroConditions, station_conditions


def station_key(index: int) -> str:
    return f"s{index:02d}"


def coordinate_lines(
    config: FanConfig, station_radius_mm: float, station_chord_mm: float,
    key: str,
) -> tuple[str, ...]:
    """Return XFOIL-format lines: TE → upper → LE → lower → TE, x/c normalized."""

    profile = generate_parametric_profile(
        config.airfoil.max_camber,
        config.airfoil.camber_position,
        config.airfoil.max_thickness,
        station_chord_mm,
        n_points=config.airfoil.points_per_surface,
        close_trailing_edge=config.airfoil.close_trailing_edge,
        designation=f"{config.name}_{key}",
    )
    points = list(reversed(profile.upper)) + list(profile.lower[1:])
    return (f"{config.name}_{key}",) + tuple(
        f"{point.x / station_chord_mm:.12g} {point.y / station_chord_mm:.12g}"
        for point in points
    )


def write_station_coordinates(
    config: FanConfig, conditions: AeroConditions, output_dir: str | Path
) -> dict[str, Any]:
    """Write one coordinate file per design station with a hashed summary."""

    directory = Path(output_dir) / "coordinates"
    directory.mkdir(parents=True, exist_ok=True)

    paths: dict[str, Path] = {}
    stations: dict[str, Any] = {}
    for index, station in enumerate(station_conditions(config, conditions)):
        key = station_key(index)
        path = directory / f"{config.name}_{key}.dat"
        lines = coordinate_lines(config, station.radius_mm, station.chord_mm, key)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        digest = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
        paths[key] = path
        stations[key] = {
            "fraction": station.fraction,
            "radius_mm": station.radius_mm,
            "chord_mm": station.chord_mm,
            "speed_m_s": station.speed_m_s,
            "re": station.re,
            "sha256": digest,
            "path": str(path),
        }
    return {"paths": paths, "stations": stations}
