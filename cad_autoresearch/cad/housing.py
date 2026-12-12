"""Simplified square housing with a circular through-duct."""

from __future__ import annotations

from cad_autoresearch.config import FanConfig


class HousingConstructionError(RuntimeError):
    """Raised when the housing cannot be built as one valid solid."""


def make_housing(config: FanConfig):
    import FreeCAD  # type: ignore
    import Part  # type: ignore

    width = config.housing.frame_width_mm
    height = config.housing.frame_height_mm
    depth = config.housing.frame_depth_mm
    duct_radius = config.housing.duct_diameter_mm / 2.0

    box = Part.makeBox(
        width,
        height,
        depth,
        FreeCAD.Vector(-width / 2.0, -height / 2.0, -depth / 2.0),
    )
    cutter = Part.makeCylinder(
        duct_radius,
        depth + 2.0,
        FreeCAD.Vector(0.0, 0.0, -depth / 2.0 - 1.0),
        FreeCAD.Vector(0.0, 0.0, 1.0),
    )
    try:
        shape = box.cut(cutter)
    except Exception as exc:
        raise HousingConstructionError(f"housing boolean cut failed: {exc}") from exc

    if not shape.isValid():
        raise HousingConstructionError("housing shape is not valid")
    if len(shape.Solids) != 1:
        raise HousingConstructionError(
            f"housing construction produced {len(shape.Solids)} solids instead of 1"
        )
    if float(shape.Volume) <= 0.0:
        raise HousingConstructionError("housing volume is not positive")
    return shape
