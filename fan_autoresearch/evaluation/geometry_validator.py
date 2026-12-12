"""Geometry-only validation using measurements from real FreeCAD shapes."""

from __future__ import annotations

import math
from pathlib import Path
import struct
import zipfile
from typing import Any

from fan_autoresearch.config import FanConfig, config_to_dict
from fan_autoresearch.evaluation.clearance_validator import add_clearance_checks
from fan_autoresearch.evaluation.report import (
    ValidationReport,
    generator_metadata,
    utc_now_iso,
)


def measure_shape(shape: Any) -> dict[str, Any]:
    """Measure a FreeCAD shape without trusting the input configuration."""

    bbox = shape.BoundBox
    vertices = shape.Vertexes
    radii = [
        math.hypot(vertex.Point.x, vertex.Point.y)
        for vertex in vertices
    ]
    cylindrical_radii: list[float] = []
    for face in shape.Faces:
        try:
            surface = face.Surface
            if surface.__class__.__name__.lower() == "cylinder":
                cylindrical_radii.append(float(surface.Radius))
        except Exception:
            continue

    return {
        "shape_type": str(shape.ShapeType),
        "is_valid": bool(shape.isValid()),
        "solid_count": len(shape.Solids),
        "face_count": len(shape.Faces),
        "vertex_count": len(vertices),
        "volume_mm3": float(shape.Volume),
        "area_mm2": float(shape.Area),
        "bbox": {
            "x_min": float(bbox.XMin),
            "x_max": float(bbox.XMax),
            "y_min": float(bbox.YMin),
            "y_max": float(bbox.YMax),
            "z_min": float(bbox.ZMin),
            "z_max": float(bbox.ZMax),
            "x_size": float(bbox.XLength),
            "y_size": float(bbox.YLength),
            "z_size": float(bbox.ZLength),
        },
        "max_radius_mm": max(radii) if radii else 0.0,
        "min_radius_mm": min(radii) if radii else 0.0,
        "cylindrical_radii_mm": sorted(set(round(r, 9) for r in cylindrical_radii)),
    }


def validate_geometry(
    config: FanConfig,
    rotor_shape: Any,
    housing_shape: Any,
    *,
    blade_count_constructed: int,
    blade_section_thicknesses_mm: list[float],
    artifacts: dict[str, str] | None = None,
) -> ValidationReport:
    """Build a complete validation report for the B0-style assembly."""

    report = ValidationReport(
        experiment_id=config.name,
        generated_at=utc_now_iso(),
        generator=generator_metadata(),
        parameters=config_to_dict(config),
        artifacts=artifacts or {},
    )
    tolerance = config.validation.tolerance_mm
    rotor = measure_shape(rotor_shape)
    housing = measure_shape(housing_shape)
    report.measurements["rotor"] = rotor
    report.measurements["housing"] = housing
    report.measurements["blade_count_constructed"] = blade_count_constructed
    report.measurements["blade_section_thicknesses_mm"] = blade_section_thicknesses_mm

    # --- configuration declarations ----------------------------------------
    report.add(
        "config.frame_width",
        "configuration",
        "pass",
        expected=config.housing.frame_width_mm,
        actual=config.housing.frame_width_mm,
        unit="mm",
        message="frame width declared in configuration",
    )
    report.add(
        "config.frame_height",
        "configuration",
        "pass",
        expected=config.housing.frame_height_mm,
        actual=config.housing.frame_height_mm,
        unit="mm",
        message="frame height declared in configuration",
    )
    report.add(
        "config.frame_depth",
        "configuration",
        "pass",
        expected=config.housing.frame_depth_mm,
        actual=config.housing.frame_depth_mm,
        unit="mm",
        message="frame depth declared in configuration",
    )
    report.add(
        "config.rotor_diameter",
        "configuration",
        "pass",
        expected=config.rotor.diameter_mm,
        actual=config.rotor.diameter_mm,
        unit="mm",
        message="nominal rotor diameter at the tip station",
    )
    report.add(
        "config.hub_diameter",
        "configuration",
        "pass",
        expected=config.rotor.hub_diameter_mm,
        actual=config.rotor.hub_diameter_mm,
        unit="mm",
        message="hub diameter declared in configuration",
    )
    report.add(
        "config.blade_count",
        "configuration",
        "pass",
        expected=config.rotor.blade_count,
        actual=config.rotor.blade_count,
        unit="count",
        message="blade count declared in configuration",
    )

    # --- rotor solid --------------------------------------------------------
    _add_bool_check(
        report,
        "geometry.rotor_valid",
        "geometry",
        rotor["is_valid"],
        "rotor shape passes FreeCAD BRep validity",
    )
    _add_equal_check(
        report,
        "geometry.rotor_solid_count",
        "geometry",
        1,
        rotor["solid_count"],
        unit="solids",
        message="rotor must be one connected solid",
    )
    _add_positive_check(
        report,
        "geometry.rotor_volume",
        "geometry",
        rotor["volume_mm3"],
        unit="mm^3",
        message="rotor volume must be positive",
    )
    _add_equal_check(
        report,
        "geometry.blade_count",
        "geometry",
        config.rotor.blade_count,
        blade_count_constructed,
        unit="blades",
        message="number of constructed blade solids",
    )

    # --- housing solid ------------------------------------------------------
    _add_bool_check(
        report,
        "geometry.housing_valid",
        "geometry",
        housing["is_valid"],
        "housing shape passes FreeCAD BRep validity",
    )
    _add_equal_check(
        report,
        "geometry.housing_solid_count",
        "geometry",
        1,
        housing["solid_count"],
        unit="solids",
        message="housing must be one connected solid",
    )
    _add_positive_check(
        report,
        "geometry.housing_volume",
        "geometry",
        housing["volume_mm3"],
        unit="mm^3",
        message="housing volume must be positive",
    )
    for axis, expected in (
        ("x_size", config.housing.frame_width_mm),
        ("y_size", config.housing.frame_height_mm),
        ("z_size", config.housing.frame_depth_mm),
    ):
        actual = housing["bbox"][axis]
        _add_close_check(
            report,
            f"geometry.housing_bbox_{axis}",
            "geometry",
            expected,
            actual,
            tolerance,
            unit="mm",
            message="measured housing bounding-box dimension",
        )

    # --- duct and blade thickness ------------------------------------------
    duct_radius = config.duct_radius_mm
    measured_duct = _select_cylindrical_radius(housing["cylindrical_radii_mm"], duct_radius)
    _add_close_check(
        report,
        "geometry.housing_duct_radius",
        "geometry",
        duct_radius,
        measured_duct,
        tolerance,
        unit="mm",
        message="measured cylindrical duct radius",
    )

    min_thickness = min(blade_section_thicknesses_mm) if blade_section_thicknesses_mm else 0.0
    report.measurements["min_measured_section_thickness_mm"] = min_thickness
    _add_ge_check(
        report,
        "geometry.min_blade_thickness",
        "geometry",
        config.validation.min_blade_thickness_mm,
        min_thickness,
        unit="mm",
        message="minimum measured airfoil section thickness (designed profile)",
    )

    # --- clearance ----------------------------------------------------------
    add_clearance_checks(
        report,
        config,
        rotor,
        housing,
        tolerance_mm=tolerance,
    )

    try:
        common = rotor_shape.common(housing_shape)
        common_volume = float(common.Volume)
    except Exception as exc:  # pragma: no cover - FreeCAD failure path
        common_volume = float("nan")
        report.add(
            "clearance.no_interference",
            "clearance",
            "fail",
            actual=None,
            message=f"boolean common volume failed: {exc}",
        )
    else:
        report.measurements["rotor_housing_common_volume_mm3"] = common_volume
        report.add(
            "clearance.no_interference",
            "clearance",
            "pass" if common_volume <= 1e-6 else "fail",
            expected="<= 1e-6",
            actual=common_volume,
            unit="mm^3",
            message="rotor and housing material must not intersect",
        )

    report.limitations.extend(
        [
            "Geometry-only evaluation: no aerodynamic, acoustic, structural, or "
            "manufacturing performance is measured.",
            "NACA 4412 is a baseline airfoil, not an optimal fan airfoil.",
            "Blade thickness is reported from designed airfoil sections, not a "
            "full medial-axis thickness measurement of the 3D solid.",
            "The actual rotor envelope is slightly larger than the nominal 36 mm "
            "tip-station diameter because chordwise offsets are tangent to the "
            "tip cylinder; both nominal and envelope clearance are reported.",
        ]
    )
    return report


def export_checks(report: ValidationReport, artifacts: dict[str, str]) -> None:
    """Verify that exported artifacts exist and are readable."""

    for name, raw_path in artifacts.items():
        path = Path(raw_path)
        report.add(
            f"export.{name}.exists",
            "export",
            "pass" if path.is_file() else "fail",
            expected="file exists",
            actual=str(path),
            message=f"{name} artifact",
        )
        if not path.is_file():
            continue
        size = path.stat().st_size
        report.add(
            f"export.{name}.size",
            "export",
            "pass" if size > 0 else "fail",
            expected="> 0 bytes",
            actual=size,
            unit="bytes",
            message=f"{name} artifact size",
        )
        suffix = path.suffix.lower()
        if suffix == ".step" or suffix == ".stp":
            _check_step(report, name, path)
        elif suffix == ".stl":
            _check_stl(report, name, path)
        elif suffix == ".fcstd":
            _check_fcstd(report, name, path)
        elif suffix == ".png":
            _check_png(report, name, path)


def _check_step(report: ValidationReport, name: str, path: Path) -> None:
    try:
        header = path.read_text(encoding="utf-8", errors="replace")[:200]
    except OSError as exc:
        report.add(f"export.{name}.readable", "export", "fail", message=str(exc))
        return
    report.add(
        f"export.{name}.readable",
        "export",
        "pass" if "ISO-10303-21" in header else "fail",
        expected="ISO-10303-21 header",
        actual=header.splitlines()[0] if header else "",
        message="STEP file header",
    )


def _check_stl(report: ValidationReport, name: str, path: Path) -> None:
    try:
        data = path.read_bytes()
    except OSError as exc:
        report.add(f"export.{name}.readable", "export", "fail", message=str(exc))
        return
    triangles = 0
    if data.startswith(b"solid") and b"facet normal" in data[:2000]:
        triangles = data.count(b"facet normal")
    elif len(data) >= 84:
        triangles = struct.unpack("<I", data[80:84])[0]
    report.add(
        f"export.{name}.triangles",
        "export",
        "pass" if triangles > 0 else "fail",
        expected="> 0 triangles",
        actual=triangles,
        unit="triangles",
        message="STL triangle count",
    )


def _check_fcstd(report: ValidationReport, name: str, path: Path) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
        ok = "Document.xml" in names
    except (OSError, zipfile.BadZipFile) as exc:
        report.add(f"export.{name}.readable", "export", "fail", message=str(exc))
        return
    report.add(
        f"export.{name}.readable",
        "export",
        "pass" if ok else "fail",
        expected="Document.xml in FCStd zip",
        actual=sorted(names)[:5],
        message="native FreeCAD document contents",
    )


def _check_png(report: ValidationReport, name: str, path: Path) -> None:
    try:
        header = path.read_bytes()[:8]
    except OSError as exc:
        report.add(f"export.{name}.readable", "export", "fail", message=str(exc))
        return
    signature = b"\x89PNG\r\n\x1a\n"
    report.add(
        f"export.{name}.readable",
        "export",
        "pass" if header == signature else "fail",
        expected="PNG signature",
        actual=header.decode("latin-1", errors="replace"),
        message="preview image header",
    )


def _select_cylindrical_radius(candidates: list[float], expected: float) -> float:
    if not candidates:
        return float("nan")
    return min(candidates, key=lambda value: abs(value - expected))


def _add_bool_check(
    report: ValidationReport,
    check_id: str,
    category: str,
    value: bool,
    message: str,
) -> None:
    report.add(
        check_id,
        category,
        "pass" if value else "fail",
        expected=True,
        actual=bool(value),
        message=message,
    )


def _add_equal_check(
    report: ValidationReport,
    check_id: str,
    category: str,
    expected: Any,
    actual: Any,
    *,
    unit: str = "",
    message: str = "",
) -> None:
    report.add(
        check_id,
        category,
        "pass" if actual == expected else "fail",
        expected=expected,
        actual=actual,
        unit=unit,
        message=message,
    )


def _add_positive_check(
    report: ValidationReport,
    check_id: str,
    category: str,
    value: float,
    *,
    unit: str = "",
    message: str = "",
) -> None:
    report.add(
        check_id,
        category,
        "pass" if value > 0.0 else "fail",
        expected="> 0",
        actual=value,
        unit=unit,
        message=message,
    )


def _add_close_check(
    report: ValidationReport,
    check_id: str,
    category: str,
    expected: float,
    actual: float,
    tolerance: float,
    *,
    unit: str = "",
    message: str = "",
) -> None:
    ok = math.isfinite(actual) and abs(actual - expected) <= tolerance
    report.add(
        check_id,
        category,
        "pass" if ok else "fail",
        expected=expected,
        actual=actual,
        unit=unit,
        message=message,
    )


def _add_ge_check(
    report: ValidationReport,
    check_id: str,
    category: str,
    expected: float,
    actual: float,
    *,
    unit: str = "",
    message: str = "",
    strict: bool = False,
) -> None:
    if not math.isfinite(actual):
        ok = False
    elif strict:
        ok = actual < expected
    else:
        ok = actual >= expected
    report.add(
        check_id,
        category,
        "pass" if ok else "fail",
        expected=f"< {expected}" if strict else f">= {expected}",
        actual=actual,
        unit=unit,
        message=message,
    )
