"""Render a preview PNG from the actual FreeCAD tessellation."""

from __future__ import annotations

from pathlib import Path
from typing import Any


def render_preview(
    rotor_shape: Any,
    housing_shape: Any,
    path: str | Path,
    size_px: tuple[int, int] = (1600, 1200),
    tolerance_mm: float = 0.08,
) -> Path:
    """Render rotor and housing tessellations with matplotlib (Agg backend)."""

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    fig = plt.figure(figsize=(size_px[0] / 120.0, size_px[1] / 120.0), dpi=120)
    ax = fig.add_subplot(1, 2, 1, projection="3d")
    ax_top = fig.add_subplot(1, 2, 2, projection="3d")

    _add_shape(
        ax,
        rotor_shape,
        tolerance_mm,
        facecolor="#3f7fbf",
        edgecolor="#17365d",
        alpha=0.95,
        label="rotor",
    )
    _add_shape(
        ax,
        housing_shape,
        tolerance_mm,
        facecolor="#c9c9c9",
        edgecolor="#707070",
        alpha=0.18,
        label="housing",
    )
    _add_shape(
        ax_top,
        rotor_shape,
        tolerance_mm,
        facecolor="#3f7fbf",
        edgecolor="#17365d",
        alpha=0.95,
        label="rotor",
    )
    _add_shape(
        ax_top,
        housing_shape,
        tolerance_mm,
        facecolor="#c9c9c9",
        edgecolor="#707070",
        alpha=0.10,
        label="housing",
    )

    bbox = rotor_shape.BoundBox
    housing_bbox = housing_shape.BoundBox
    max_xy = max(
        abs(bbox.XMin),
        abs(bbox.XMax),
        abs(bbox.YMin),
        abs(bbox.YMax),
        abs(housing_bbox.XMin),
        abs(housing_bbox.XMax),
        abs(housing_bbox.YMin),
        abs(housing_bbox.YMax),
    )
    z_span = max(abs(housing_bbox.ZMin), abs(housing_bbox.ZMax), 1.0)

    for axis in (ax, ax_top):
        axis.set_xlim(-max_xy * 1.05, max_xy * 1.05)
        axis.set_ylim(-max_xy * 1.05, max_xy * 1.05)
        axis.set_zlim(-z_span * 1.2, z_span * 1.2)
        axis.set_box_aspect((1.0, 1.0, 0.42))
        axis.set_xlabel("X (mm)")
        axis.set_ylabel("Y (mm)")
        axis.set_zlabel("Z (mm)")
        axis.grid(True, alpha=0.25)

    ax.view_init(elev=28.0, azim=-55.0)
    ax.set_title("B0 rotor + housing — isometric")
    ax_top.view_init(elev=88.0, azim=-90.0)
    ax_top.set_title("B0 — rotor plane (top)")

    fig.suptitle("cad_autoresearch B0 — geometry preview", fontsize=14)
    fig.tight_layout()
    fig.savefig(path, format="png", bbox_inches="tight")
    plt.close(fig)
    return path


def _add_shape(
    axis: Any,
    shape: Any,
    tolerance_mm: float,
    *,
    facecolor: str,
    edgecolor: str,
    alpha: float,
    label: str,
) -> None:
    import numpy as np
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    vertices, facets = shape.tessellate(tolerance_mm)
    if not facets:
        return
    points = np.array([[vertex.x, vertex.y, vertex.z] for vertex in vertices])
    triangles = points[np.asarray(facets, dtype=int)]
    collection = Poly3DCollection(
        triangles,
        facecolors=facecolor,
        edgecolors=edgecolor,
        linewidths=0.12,
        alpha=alpha,
        label=label,
    )
    axis.add_collection3d(collection)
