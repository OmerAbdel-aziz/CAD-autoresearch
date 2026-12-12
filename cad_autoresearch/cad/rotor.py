"""Rotor assembly: hub plus equally spaced blades."""

from __future__ import annotations

from dataclasses import dataclass

from cad_autoresearch.config import FanConfig
from cad_autoresearch.cad.blade import BladeConstructionError, blade_azimuths, make_blade_solid


class RotorConstructionError(RuntimeError):
    """Raised when the rotor cannot be fused into one valid solid."""


@dataclass(frozen=True)
class RotorBuildResult:
    shape: object
    hub_shape: object
    blade_shapes: tuple[object, ...]
    azimuths_deg: tuple[float, ...]

    @property
    def blade_count(self) -> int:
        return len(self.blade_shapes)


def make_hub(config: FanConfig):
    import FreeCAD  # type: ignore
    import Part  # type: ignore

    radius = config.rotor.hub_diameter_mm / 2.0
    height = config.rotor.hub_height_mm
    return Part.makeCylinder(
        radius,
        height,
        FreeCAD.Vector(0.0, 0.0, -height / 2.0),
        FreeCAD.Vector(0.0, 0.0, 1.0),
    )


def make_rotor(config: FanConfig) -> RotorBuildResult:
    """Build and fuse the hub and all blades into one connected solid."""

    import Part  # type: ignore

    hub = make_hub(config)
    azimuths = blade_azimuths(config.rotor.blade_count)
    blades = []
    for azimuth in azimuths:
        try:
            blades.append(make_blade_solid(config, azimuth))
        except BladeConstructionError as exc:
            raise RotorConstructionError(
                f"blade at azimuth {azimuth:.3f} deg failed: {exc}"
            ) from exc

    try:
        fused = hub
        for blade in blades:
            fused = fused.fuse(blade)
    except Exception as exc:
        raise RotorConstructionError(f"hub/blade fusion failed: {exc}") from exc

    try:
        cleaned = fused.removeSplitter()
        if cleaned.isValid() and len(cleaned.Solids) == 1:
            fused = cleaned
    except Exception:
        pass

    if not fused.isValid():
        raise RotorConstructionError("fused rotor shape is not valid")
    solids = fused.Solids
    if len(solids) != 1:
        volumes = [float(s.Volume) for s in solids]
        raise RotorConstructionError(
            f"rotor fusion produced {len(solids)} solids instead of 1; "
            f"volumes={volumes}. The blades may not overlap the hub."
        )
    rotor = solids[0]
    if not rotor.isValid() or float(rotor.Volume) <= 0.0:
        raise RotorConstructionError("fused rotor solid is invalid or has no volume")
    return RotorBuildResult(
        shape=rotor,
        hub_shape=hub,
        blade_shapes=tuple(blades),
        azimuths_deg=azimuths,
    )
