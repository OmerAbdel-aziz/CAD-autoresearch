"""libxfoil bridge: calls the conda-provided XFOIL library via ctypes."""

from __future__ import annotations

from dataclasses import dataclass
import ctypes as ct
import os
from pathlib import Path
from typing import Any, Mapping


@dataclass(frozen=True)
class XfoilPoint:
    cl: float
    cd: float
    cm: float
    converged: bool
    log: str


class XfoilOptions(ct.Structure):
    _fields_ = [
        ("ncrit", ct.c_double),
        ("xtript", ct.c_double),
        ("xtripb", ct.c_double),
        ("viscous_mode", ct.c_bool),
        ("silent_mode", ct.c_bool),
        ("maxit", ct.c_int),
        ("vaccel", ct.c_double),
    ]


class XfoilGeomOptions(ct.Structure):
    _fields_ = [
        ("npan", ct.c_int),
        ("cvpar", ct.c_double),
        ("cterat", ct.c_double),
        ("ctrrat", ct.c_double),
        ("xsref1", ct.c_double),
        ("xsref2", ct.c_double),
        ("xpref1", ct.c_double),
        ("xpref2", ct.c_double),
    ]


def library_path(explicit: str | None = None) -> Path:
    candidates = [
        explicit,
        os.environ.get("FAN_AERO_LIB"),
        str(Path(ct.__file__).resolve().parents[1] / ".." / "lib" / "libxfoil.so"),
        "/home/omer/miniconda3/envs/fan-aero/lib/libxfoil.so",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return Path(candidate)
    raise FileNotFoundError("libxfoil.so not found; install the fan-aero environment")


def _load_library(explicit: str | None):
    path = library_path(explicit)
    library = ct.CDLL(str(path))
    void = ct.c_void_p
    doubles = ct.POINTER(ct.c_double)
    integers = ct.POINTER(ct.c_int)
    boolean = ct.POINTER(ct.c_bool)
    library.xfoil_init.argtypes = [void]
    library.xfoil_defaults.argtypes = [void, ct.POINTER(XfoilOptions)]
    library.xfoil_set_buffer_airfoil.argtypes = [void, doubles, doubles, integers]
    library.xfoil_set_paneling.argtypes = [void, ct.POINTER(XfoilGeomOptions)]
    library.xfoil_smooth_paneling.argtypes = [void, integers]
    library.xfoil_set_reynolds_number.argtypes = [void, doubles]
    library.xfoil_set_mach_number.argtypes = [void, doubles]
    library.xfoil_specal.argtypes = [
        void, doubles, doubles, doubles, doubles, doubles, boolean, integers
    ]
    library.xfoil_cleanup.argtypes = [void]
    return library, path


def run_xfoil_lib(request: Mapping[str, Any]) -> XfoilPoint:
    """Run one alpha via libxfoil and return parsed coefficients."""

    output = Path(request["output_dir"])
    output.mkdir(parents=True, exist_ok=True)
    name = f"{request['station']}_a{float(request['aoa_deg']):+06.2f}".replace(".", "p")
    log = output / f"{name}.log"

    lines = Path(request["dat_path"]).read_text(encoding="utf-8").strip().splitlines()[1:]
    points = [tuple(map(float, line.split())) for line in lines]
    count = ct.c_int(len(points))
    xs = (ct.c_double * len(points))(*[point[0] for point in points])
    zs = (ct.c_double * len(points))(*[point[1] for point in points])

    library, path = _load_library(request.get("lib_path"))
    state = (ct.c_ubyte * (1024 * 1024))()
    pointer = ct.cast(state, ct.c_void_p)

    options = XfoilOptions(
        float(request["ncrit"]), 1.0, 1.0, True, True,
        int(request["max_iterations"]), 0.01,
    )
    geometry = XfoilGeomOptions(160, 1.0, 0.15, 0.2, 1.0, 1.0, 1.0, 1.0)
    alpha_spec = ct.c_double(float(request["aoa_deg"]))
    alpha = ct.c_double()
    cl = ct.c_double()
    cd = ct.c_double()
    cm = ct.c_double()
    converged = ct.c_bool(False)
    status = ct.c_int(-99)
    smooth_status = ct.c_int(-99)
    reynolds = ct.c_double(float(request["re"]))
    mach = ct.c_double(float(request["mach"]))

    try:
        library.xfoil_init(pointer)
        library.xfoil_defaults(pointer, ct.byref(options))
        library.xfoil_set_buffer_airfoil(pointer, xs, zs, ct.byref(count))
        library.xfoil_set_paneling(pointer, ct.byref(geometry))
        library.xfoil_smooth_paneling(pointer, ct.byref(smooth_status))
        library.xfoil_set_reynolds_number(pointer, ct.byref(reynolds))
        library.xfoil_set_mach_number(pointer, ct.byref(mach))
        library.xfoil_specal(
            pointer, ct.byref(alpha_spec), ct.byref(alpha), ct.byref(cl),
            ct.byref(cd), ct.byref(cm), ct.byref(converged), ct.byref(status),
        )
    finally:
        library.xfoil_cleanup(pointer)

    sane = abs(cl.value) < 100.0 and abs(cd.value) < 100.0 and abs(cm.value) < 100.0
    ok = status.value == 0 and smooth_status.value == 0 and bool(converged.value) and sane
    log.write_text(
        "\n".join(
            [
                f"library: {path}",
                f"re: {request['re']}  mach: {request['mach']}  ncrit: {request['ncrit']}",
                f"alpha_spec: {alpha_spec.value}  alpha: {alpha.value}",
                f"CL: {cl.value}  CD: {cd.value}  CM: {cm.value}",
                f"smooth_status: {smooth_status.value}  status: {status.value}",
                f"converged: {bool(converged.value)}  sane: {sane}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return XfoilPoint(
        cl=cl.value if sane else 0.0,
        cd=cd.value if sane else 0.0,
        cm=cm.value if sane else 0.0,
        converged=ok,
        log=str(log),
    )
