"""FDM printability screening — geometric checks only, no strength claims."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping

from ..config import FanConfig
from .compare import load_review_config

DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "configs" / "review_b0.json"


def screen_fdm(
    config: FanConfig,
    measurements: Mapping[str, Any],
    *,
    review_config_path: str | Path | None = None,
) -> dict[str, Any]:
    settings = load_review_config(review_config_path or DEFAULT_CONFIG)

    tip_thickness = measurements.get(
        "min_measured_section_thickness_mm",
        config.airfoil.max_thickness * config.tip_station.chord_mm,
    )
    clearance = measurements.get(
        "envelope_clearance_mm", config.nominal_tip_clearance_mm
    )
    checks = [
        {
            "id": "fdm.tip_thickness",
            "status": "pass" if tip_thickness >= settings.min_wall_mm else "fail",
            "expected": settings.min_wall_mm,
            "actual": tip_thickness,
            "message": "minimum section thickness vs assumed printable wall",
        },
        {
            "id": "fdm.root_embed",
            "status": "pass" if config.blade.root_embed_mm > 0.0 else "fail",
            "expected": "> 0 mm",
            "actual": config.blade.root_embed_mm,
            "message": "blade root embed into hub",
        },
        {
            "id": "fdm.clearance",
            "status": "pass" if clearance > 0.0 else "fail",
            "expected": "> 0 mm",
            "actual": clearance,
            "message": "rotor-to-duct clearance",
        },
        {
            "id": "fdm.axial_fit",
            "status": (
                "pass" if config.rotor.hub_height_mm <= config.housing.frame_depth_mm - 1.0
                else "fail"
            ),
            "expected": config.housing.frame_depth_mm - 1.0,
            "actual": config.rotor.hub_height_mm,
            "message": "hub axial fit inside frame",
        },
    ]
    status = "fail" if any(c["status"] == "fail" for c in checks) else "pass"
    return {
        "status": status,
        "checks": checks,
        "assumptions": {
            "process": "FDM polymer prototype",
            "nozzle_mm": settings.nozzle_mm,
            "layer_height_mm": settings.layer_height_mm,
            "min_wall_mm": settings.min_wall_mm,
        },
        "limitations": [
            "No FEA was performed; no strength or lifetime claim is made.",
            "FDM assumptions are unverified process parameters, not measured capability.",
        ],
    }
