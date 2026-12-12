"""NACA four-digit airfoil geometry.

The implementation follows the standard NACA four-digit thickness and camber
equations.  Coordinates are returned in millimetres; the leading edge is at
x = 0 and the trailing edge at x = chord.  No FreeCAD dependency is used here.
"""

from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class Point2D:
    x: float
    y: float


@dataclass(frozen=True)
class AirfoilProfile:
    """A closed NACA profile.

    ``upper`` and ``lower`` run from the leading edge (index 0) to the trailing
    edge (index -1).  ``outline`` is a closed polygon ordered
    trailing-edge -> upper surface -> leading edge -> lower surface ->
    trailing-edge.  The duplicate trailing-edge point is omitted for a closed
    trailing edge; the final segment closes the polygon.
    """

    designation: str
    chord_mm: float
    upper: tuple[Point2D, ...]
    lower: tuple[Point2D, ...]
    outline: tuple[Point2D, ...]
    max_camber_mm: float
    max_thickness_mm: float
    close_trailing_edge: bool

    @property
    def leading_edge(self) -> Point2D:
        return self.upper[0]

    @property
    def trailing_edge_upper(self) -> Point2D:
        return self.upper[-1]

    @property
    def trailing_edge_lower(self) -> Point2D:
        return self.lower[-1]


def parse_designation(designation: str) -> tuple[float, float, float]:
    """Return ``(m, p, t)`` for a NACA four-digit designation.

    ``m`` is the maximum camber fraction, ``p`` the camber position fraction,
    and ``t`` the maximum thickness fraction.
    """

    if not isinstance(designation, str) or len(designation) != 4 or not designation.isdigit():
        raise ValueError(f"invalid NACA four-digit designation: {designation!r}")
    m = int(designation[0]) / 100.0
    p = int(designation[1]) / 10.0
    t = int(designation[2:]) / 100.0
    if m == 0.0 and p != 0.0:
        raise ValueError(
            f"invalid NACA designation {designation!r}: camber position must be 0 "
            "when maximum camber is 0"
        )
    if t <= 0.0:
        raise ValueError(f"invalid NACA designation {designation!r}: thickness must be > 0")
    return m, p, t


def cosine_spacing(n_points: int) -> tuple[float, ...]:
    """Return ``n_points`` cosine-spaced chord fractions in [0, 1]."""

    if n_points < 3:
        raise ValueError("n_points must be at least 3")
    values = [0.5 * (1.0 - math.cos(math.pi * i / (n_points - 1))) for i in range(n_points)]
    values[0] = 0.0
    values[-1] = 1.0
    return tuple(values)


def thickness_distribution(x: float, thickness: float, close_trailing_edge: bool = True) -> float:
    """NACA four-digit half-thickness at chord fraction ``x``."""

    if not 0.0 <= x <= 1.0:
        raise ValueError(f"chord fraction must lie in [0, 1], got {x}")
    te_coefficient = -0.1036 if close_trailing_edge else -0.1015
    return 5.0 * thickness * (
        0.2969 * math.sqrt(x)
        - 0.1260 * x
        - 0.3516 * x * x
        + 0.2843 * x * x * x
        + te_coefficient * x * x * x * x
    )


def camber_line(
    x: float,
    max_camber: float,
    camber_position: float,
) -> tuple[float, float]:
    """Return ``(y_c, dy_c/dx)`` for the NACA camber line."""

    if not 0.0 <= x <= 1.0:
        raise ValueError(f"chord fraction must lie in [0, 1], got {x}")
    if max_camber == 0.0:
        return 0.0, 0.0
    if not 0.0 < camber_position < 1.0:
        raise ValueError("camber_position must lie strictly between 0 and 1")
    if x < camber_position:
        yc = (max_camber / camber_position**2) * (
            2.0 * camber_position * x - x * x
        )
        dyc = (2.0 * max_camber / camber_position**2) * (camber_position - x)
    else:
        yc = (max_camber / (1.0 - camber_position) ** 2) * (
            (1.0 - 2.0 * camber_position) + 2.0 * camber_position * x - x * x
        )
        dyc = (2.0 * max_camber / (1.0 - camber_position) ** 2) * (
            camber_position - x
        )
    return yc, dyc


def generate_parametric_profile(
    max_camber: float,
    camber_position: float,
    max_thickness: float,
    chord_mm: float,
    n_points: int = 81,
    close_trailing_edge: bool = True,
    designation: str = "custom",
) -> AirfoilProfile:
    """Generate a closed profile from explicit continuous NACA parameters.

    ``designation`` is only a label; geometry is driven by the three explicit
    parameters.  ``n_points`` is the number of cosine-spaced samples per
    surface.  The outline contains no repeated consecutive points and is
    deterministic.
    """

    for name, value in (
        ("max_camber", max_camber),
        ("camber_position", camber_position),
        ("max_thickness", max_thickness),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number")
    if not math.isfinite(chord_mm) or chord_mm <= 0.0:
        raise ValueError("chord_mm must be a positive finite number")
    if max_camber < 0.0:
        raise ValueError("max_camber must be >= 0")
    if not 0.0 <= camber_position <= 1.0:
        raise ValueError("camber_position must lie in [0, 1]")
    if max_camber > 0.0 and not 0.0 < camber_position < 1.0:
        raise ValueError("camber_position must lie strictly inside (0, 1) when cambered")
    if max_thickness <= 0.0:
        raise ValueError("max_thickness must be > 0")

    xs = cosine_spacing(n_points)

    upper: list[Point2D] = []
    lower: list[Point2D] = []
    for x in xs:
        yt = thickness_distribution(x, max_thickness, close_trailing_edge)
        yc, dyc = camber_line(x, max_camber, camber_position)
        theta = math.atan(dyc)
        sin_theta = math.sin(theta)
        cos_theta = math.cos(theta)

        xu = x - yt * sin_theta
        yu = yc + yt * cos_theta
        xl = x + yt * sin_theta
        yl = yc - yt * cos_theta

        # The standard formulas can produce a tiny negative x near the leading
        # edge for cambered sections.  Clamp to zero so the profile is valid.
        xu = max(0.0, xu)
        xl = max(0.0, xl)

        upper.append(Point2D(xu * chord_mm, yu * chord_mm))
        lower.append(Point2D(xl * chord_mm, yl * chord_mm))

    outline = _build_outline(upper, lower)
    max_camber_mm = max((u.y + l.y) / 2.0 for u, l in zip(upper, lower))
    max_thickness_mm = max(u.y - l.y for u, l in zip(upper, lower))

    return AirfoilProfile(
        designation=designation,
        chord_mm=chord_mm,
        upper=tuple(upper),
        lower=tuple(lower),
        outline=tuple(outline),
        max_camber_mm=max_camber_mm,
        max_thickness_mm=max_thickness_mm,
        close_trailing_edge=close_trailing_edge,
    )


def generate_naca_profile(
    designation: str,
    chord_mm: float,
    n_points: int = 81,
    close_trailing_edge: bool = True,
) -> AirfoilProfile:
    """Generate a closed NACA four-digit profile scaled to ``chord_mm``."""

    max_camber, camber_position, max_thickness = parse_designation(designation)
    return generate_parametric_profile(
        max_camber,
        camber_position,
        max_thickness,
        chord_mm,
        n_points=n_points,
        close_trailing_edge=close_trailing_edge,
        designation=designation,
    )


def _build_outline(
    upper: list[Point2D],
    lower: list[Point2D],
) -> list[Point2D]:
    if len(upper) != len(lower) or len(upper) < 3:
        raise ValueError("upper and lower surfaces must have the same length >= 3")

    points: list[Point2D] = [upper[-1]]
    points.extend(reversed(upper[:-1]))
    points.extend(lower[1:])

    # A closed trailing edge produces coincident first/last points.  Remove the
    # duplicate; the wire is still closed by the final segment.
    if _same_point(points[0], points[-1]):
        points.pop()

    for a, b in zip(points, points[1:]):
        if _same_point(a, b):
            raise ValueError("airfoil outline contains consecutive duplicate points")
    return points


def _same_point(a: Point2D, b: Point2D, tolerance: float = 1e-12) -> bool:
    return abs(a.x - b.x) <= tolerance and abs(a.y - b.y) <= tolerance
