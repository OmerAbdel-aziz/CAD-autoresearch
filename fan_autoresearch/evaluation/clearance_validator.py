"""Clearance measurements and checks.

Kept separate from general geometry validity so a future aerodynamic evaluator
can reuse the same measured-clearance contract.
"""

from __future__ import annotations

import math
from typing import Any

from fan_autoresearch.config import FanConfig
from fan_autoresearch.evaluation.report import ValidationReport


def add_clearance_checks(
    report: ValidationReport,
    config: FanConfig,
    rotor_measurement: dict[str, Any],
    housing_measurement: dict[str, Any],
    *,
    tolerance_mm: float | None = None,
) -> dict[str, float]:
    """Add nominal and actual clearance checks; return the measured values."""

    tolerance = tolerance_mm if tolerance_mm is not None else config.validation.tolerance_mm
    duct_radius = _select_cylindrical_radius(
        housing_measurement.get("cylindrical_radii_mm", []),
        config.duct_radius_mm,
    )
    rotor_max_radius = float(rotor_measurement["max_radius_mm"])
    nominal_clearance = duct_radius - config.tip_station.radius_mm
    envelope_clearance = duct_radius - rotor_max_radius

    report.measurements["nominal_tip_clearance_mm"] = nominal_clearance
    report.measurements["envelope_clearance_mm"] = envelope_clearance
    report.measurements["rotor_max_radius_mm"] = rotor_max_radius
    report.measurements["measured_duct_radius_mm"] = duct_radius

    report.add(
        "clearance.nominal_tip_station",
        "clearance",
        "pass"
        if math.isfinite(nominal_clearance)
        and abs(nominal_clearance - config.validation.nominal_tip_clearance_mm) <= tolerance
        else "fail",
        expected=config.validation.nominal_tip_clearance_mm,
        actual=nominal_clearance,
        unit="mm",
        message="nominal clearance from duct radius to tip station radius",
    )
    report.add(
        "clearance.rotor_fits_in_duct",
        "clearance",
        "pass" if math.isfinite(duct_radius) and rotor_max_radius < duct_radius else "fail",
        expected=f"< {duct_radius}",
        actual=rotor_max_radius,
        unit="mm",
        message="actual rotor envelope radius must be smaller than the measured duct radius",
    )
    report.add(
        "clearance.envelope_positive",
        "clearance",
        "pass" if envelope_clearance >= 0.0 else "fail",
        expected=">= 0",
        actual=envelope_clearance,
        unit="mm",
        message="actual envelope clearance must be non-negative",
    )
    report.add(
        "clearance.envelope_value",
        "clearance",
        "pass" if envelope_clearance >= 0.0 else "fail",
        expected=">= 0",
        actual=envelope_clearance,
        unit="mm",
        message=(
            "chord sweep makes the envelope clearance smaller than the nominal "
            "tip-station clearance"
        ),
    )

    half_depth = config.housing.frame_depth_mm / 2.0
    rotor_z_min = float(rotor_measurement["bbox"]["z_min"])
    rotor_z_max = float(rotor_measurement["bbox"]["z_max"])
    report.add(
        "clearance.rotor_axial_inside",
        "clearance",
        "pass" if -rotor_z_min <= half_depth + tolerance else "fail",
        expected=f"<= {half_depth}",
        actual=-rotor_z_min,
        unit="mm",
        message="rotor must stay inside the housing depth on the -Z side",
    )
    report.add(
        "clearance.rotor_axial_inside_positive_z",
        "clearance",
        "pass" if rotor_z_max <= half_depth + tolerance else "fail",
        expected=f"<= {half_depth}",
        actual=rotor_z_max,
        unit="mm",
        message="rotor must stay inside the housing depth on the +Z side",
    )

    return {
        "duct_radius_mm": duct_radius,
        "rotor_max_radius_mm": rotor_max_radius,
        "nominal_clearance_mm": nominal_clearance,
        "envelope_clearance_mm": envelope_clearance,
    }


def _select_cylindrical_radius(candidates: list[float], expected: float) -> float:
    if not candidates:
        return float("nan")
    return min(candidates, key=lambda value: abs(float(value) - expected))
