"""Deterministic OpenFOAM case writer for the fan CFD evaluator."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

from ..config import FanConfig
from .conditions import CfdConditions


def _header(object_name: str, location: str = "system") -> str:
    return (
        "FoamFile\n{\n"
        "    version     2.0;\n"
        "    format      ascii;\n"
        "    class       dictionary;\n"
        f'    location    "{location}";\n'
        f"    object      {object_name};\n"
        "}\n\n"
    )


def block_mesh_dict() -> str:
    return _header("blockMeshDict", "system") + """
scale 1;
vertices
(
    (-0.06 -0.06 -0.03) (0.06 -0.06 -0.03)
    (0.06 0.06 -0.03) (-0.06 0.06 -0.03)
    (-0.06 -0.06 0.03) (0.06 -0.06 0.03)
    (0.06 0.06 0.03) (-0.06 0.06 0.03)
);
blocks ( hex (0 1 2 3 4 5 6 7) (40 40 20) simpleGrading (1 1 1) );
edges ();
boundary
(
    inlet  { type patch; faces ( (0 3 2 1) ); }
    outlet { type patch; faces ( (4 5 6 7) ); }
    walls
    {
        type wall;
        faces ( (0 4 7 3) (1 2 6 5) (0 1 5 4) (3 7 6 2) );
    }
);
mergePatchPairs ();
"""


def snappy_mesh_dict() -> str:
    return _header("snappyHexMeshDict", "system") + """
castellatedMesh true;
snap true;
addLayers true;
debug 0;
geometry
{
    rotor.stl   { type triSurfaceMesh; name rotor; }
    housing.stl { type triSurfaceMesh; name housing; }
}
castellatedMeshControls
{
    maxLocalCells 1000000;
    maxGlobalCells 2000000;
    minRefinementCells 10;
    maxLoadUnbalance 0.10;
    nCellsBetweenLevels 2;
    features ();
    refinementSurfaces
    {
        rotor   { level (2 2); cellZone rotorZone; cellZoneInside inside; }
        housing { level (1 1); }
    }
    resolveFeatureAngle 30;
    refinementRegions {}
    locationInMesh (0 0 0.025);
    allowFreeStandingZoneFaces true;
}
snapControls
{
    nSmoothPatch 3;
    tolerance 2.0;
    nSolveIter 30;
    nRelaxIter 5;
}
addLayersControls
{
    relativeSizes true;
    layers { rotor { nSurfaceLayers 2; } }
    featureAngle 180;
    slipFeatureAngle 30;
    expansionRatio 1.2;
    finalLayerThickness 0.3;
    minThickness 0.05;
    nGrow 0;
    nRelaxIter 5;
    nSmoothSurfaceNormals 1;
    nSmoothNormals 3;
    nSmoothThickness 10;
    maxFaceThicknessRatio 0.5;
    maxThicknessToMedialRatio 0.3;
    minMedialAxisAngle 90;
    nBufferCellsNoExtrude 0;
    nLayerIter 50;
}
meshQualityControls
{
    maxNonOrtho 65;
    maxBoundarySkewness 20;
    maxInternalSkewness 4;
    maxConcave 80;
    minVol 1e-13;
    minTetQuality 1e-9;
    minArea -1;
    minTwist 0.02;
    minDeterminant 0.001;
    minFaceWeight 0.02;
    minVolRatio 0.01;
    minTriangleTwist -1;
    nSmoothScale 4;
    errorReduction 0.75;
}
writeFlags ( mesh );
mergeTolerance 1e-6;
"""


def mrf_properties(rpm: float) -> str:
    omega = 2.0 * math.pi * rpm / 60.0
    return _header("MRFProperties", "constant") + f"""
MRF
{{
    cellZone        rotorZone;
    nonRotatingPatches (inlet outlet);
    origin          (0 0 0);
    axis            (0 0 1);
    omega           {omega:.9g};
}}
"""


def transport_properties(conditions: CfdConditions) -> str:
    return _header("transportProperties", "constant") + f"""
transportModel  Newtonian;
nu              [0 2 -1 0 0 0 0] {conditions.nu_m2_s:.9g};
"""


def turbulence_properties() -> str:
    return _header("turbulenceProperties", "constant") + """
simulationType  RAS;
RAS
{
    RASModel        kOmegaSST;
    turbulence      on;
    printCoeffs     on;
}
"""


def control_dict(conditions: CfdConditions) -> str:
    return _header("controlDict") + f"""
application     {conditions.solver};
startFrom       startTime;
startTime       0;
stopAt          endTime;
endTime         {conditions.max_iterations};
deltaT          1;
writeControl    timeStep;
writeInterval   {conditions.max_iterations};
purgeWrite      0;
writeFormat     ascii;
writePrecision  6;
writeCompression off;
timeFormat      general;
timePrecision  6;
runTimeModifiable true;
functions
{{
    forces
    {{
        type            forces;
        functionObjectLibs ("libforces.so");
        patches         (rotor);
        log             true;
        rho             rhoInf;
        rhoInf          {conditions.air_density_kg_m3:.9g};
        CofR            (0 0 0);
        writeFields     no;
    }}
}}
"""


def fv_schemes() -> str:
    return _header("fvSchemes") + """
ddtSchemes { default steadyState; }
gradSchemes { default Gauss linear; }
divSchemes
{
    default none;
    div(phi,U) bounded Gauss linearUpwind grad(U);
    div(phi,k) bounded Gauss upwind;
    div(phi,omega) bounded Gauss upwind;
    div((nuEff*dev2(T(grad(U))))) Gauss linear;
}
laplacianSchemes { default Gauss linear corrected; }
interpolationSchemes { default linear; }
snGradSchemes { default corrected; }
"""


def fv_solution() -> str:
    return _header("fvSolution") + """
solvers
{
    p
    {
        solver GAMG;
        smoother GaussSeidel;
        tolerance 1e-6;
        relTol 0.01;
    }
    U
    {
        solver smoothSolver;
        smoother symGaussSeidel;
        tolerance 1e-7;
        relTol 0.01;
    }
    k
    {
        solver smoothSolver;
        smoother symGaussSeidel;
        tolerance 1e-7;
        relTol 0.01;
    }
    omega
    {
        solver smoothSolver;
        smoother symGaussSeidel;
        tolerance 1e-7;
        relTol 0.01;
    }
}
SIMPLE
{
    nNonOrthogonalCorrectors 0;
    consistent yes;
    residualControl
    {
        p 1e-4;
        U 1e-4;
    }
}
relaxationFactors
{
    equations { U 0.7; k 0.7; omega 0.7; }
    fields { p 0.3; }
}
"""


def field_files(velocity: float, conditions: CfdConditions) -> dict[str, str]:
    intensity = 0.05
    k = 1.5 * (intensity * velocity) ** 2
    omega = math.sqrt(k) / (0.09 * 0.038)
    u = _header("U", "0") + f"""
dimensions [0 1 -1 0 0 0 0];
internalField uniform (0 0 {velocity:.9g});
boundaryField
{{
    inlet  {{ type fixedValue; value uniform (0 0 {velocity:.9g}); }}
    outlet {{ type zeroGradient; }}
    walls  {{ type noSlip; }}
    rotor  {{ type noSlip; }}
    housing {{ type noSlip; }}
}}
"""
    p = _header("p", "0") + """
dimensions [0 2 -2 0 0 0 0];
internalField uniform 0;
boundaryField
{
    inlet   { type zeroGradient; }
    outlet  { type fixedValue; value uniform 0; }
    walls   { type zeroGradient; }
    rotor   { type zeroGradient; }
    housing { type zeroGradient; }
}
"""
    k_field = _header("k", "0") + f"""
dimensions [0 2 -2 0 0 0 0];
internalField uniform {k:.9g};
boundaryField
{{
    inlet {{ type fixedValue; value uniform {k:.9g}; }}
    outlet {{ type zeroGradient; }}
    walls {{ type kqRWallFunction; value uniform {k:.9g}; }}
    rotor {{ type kqRWallFunction; value uniform {k:.9g}; }}
    housing {{ type kqRWallFunction; value uniform {k:.9g}; }}
}}
"""
    omega_field = _header("omega", "0") + f"""
dimensions [0 0 -1 0 0 0 0];
internalField uniform {omega:.9g};
boundaryField
{{
    inlet {{ type fixedValue; value uniform {omega:.9g}; }}
    outlet {{ type zeroGradient; }}
    walls {{ type omegaWallFunction; value uniform {omega:.9g}; }}
    rotor {{ type omegaWallFunction; value uniform {omega:.9g}; }}
    housing {{ type omegaWallFunction; value uniform {omega:.9g}; }}
}}
"""
    return {"U": u, "p": p, "k": k_field, "omega": omega_field}


def build_case(
    config: FanConfig,
    conditions: CfdConditions,
    output_dir: str | Path,
    *,
    velocity: float | None = None,
    rpm: float | None = None,
) -> dict[str, Any]:
    """Write a full case tree and return a deterministic summary."""

    if velocity is None:
        velocity = conditions.inlet_velocities_m_s[0]
    if rpm is None:
        rpm = config.operating.rpm
    root = Path(output_dir)
    contents: dict[str, str] = {
        "system/blockMeshDict": block_mesh_dict(),
        "system/snappyHexMeshDict": snappy_mesh_dict(),
        "system/controlDict": control_dict(conditions),
        "system/fvSchemes": fv_schemes(),
        "system/fvSolution": fv_solution(),
        "constant/MRFProperties": mrf_properties(rpm),
        "constant/transportProperties": transport_properties(conditions),
        "constant/turbulenceProperties": turbulence_properties(),
    }
    for name, text in field_files(velocity, conditions).items():
        contents[f"0/{name}"] = text

    files: dict[str, str] = {}
    for relative, text in sorted(contents.items()):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        files[Path(relative).name] = str(path)

    payload = {
        "generator": "cad_autoresearch.cfd.case",
        "velocity_m_s": velocity,
        "rpm": rpm,
        "files": {Path(relative).name: text for relative, text in contents.items()},
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return {
        "case_dir": str(root),
        "files": files,
        "velocity_m_s": velocity,
        "rpm": rpm,
        "sha256": digest,
    }
