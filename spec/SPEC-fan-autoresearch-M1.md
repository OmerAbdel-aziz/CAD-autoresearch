# Spec: Fan Autoresearch CAD Foundation — Milestone 1 (B0)

Status: implemented — M1 close-out verified 2026-12-12
Source: implementation brief supplied 2026-12-12
Owner: mechanical CAD automation / computational geometry

## Objective

Add a deterministic, parametric CAD foundation to the existing airfoil
self-noise repository without changing the ML notebook, its data flow, or its
documentation.

Milestone 1 must prove one complete chain:

```
baseline_b0.json
  -> validated parameters
  -> NACA 4412 sections
  -> 5-blade rotor + hub
  -> simplified 40 x 40 x 10 mm housing
  -> FreeCAD geometry validation
  -> FCStd / STEP / STL / JSON / PNG exports
```

The output is a reproducible baseline experiment record (`B0`) that a future
autoresearch loop can compare candidates against. No aerodynamic claims are
made in this milestone.

## Existing project preservation

This milestone starts the **main `fan_autoresearch` system**. The notebook below
is an earlier standalone, built-and-tested component preserved as written.

The existing project is a single Jupyter notebook plus README:

- `airfoil_classification.ipynb` — self-contained PyTorch classifier.
- `README.md` — project narrative and quick start.
- No `requirements.txt`, `models/`, dataset, or other source files are
  currently checked in. The notebook creates `models/airfoil_best.pth` at
  runtime.

Rules for this milestone:

- Do not edit or replace `airfoil_classification.ipynb`.
- Do not remove or rewrite existing README content; append a short link to the
  new module only.
- Add all new code under `fan_autoresearch/` plus `spec/` and `tasks/`.
- Do not install, upgrade, or remove packages in the existing Python/conda
  environment used by the notebook.
- FreeCAD is optional at the repository level: pure geometry tests must run
  without it; CAD integration tests must skip with a clear message when it is
  unavailable.

## B0 parameters

All values below live in `fan_autoresearch/configs/baseline_b0.json`. The CAD
code reads them from that file and does not hardcode them.

| Parameter | Value |
|---|---:|
| Frame width / height / depth | 40 / 40 / 10 mm |
| Duct inner diameter | 38 mm |
| Rotor diameter | 36 mm |
| Hub diameter | 14 mm |
| Blade count | 5 |
| Rotational speed | 5,000 RPM |
| Supply voltage | 12 V |
| Airfoil | NACA 4412 |
| Max camber | 0.04 at 0.40 chord |
| Max thickness | 0.12 chord |
| Root radius / tip radius | 7 / 18 mm |
| Root chord / tip chord | 9 / 5.5 mm |
| Root pitch / tip pitch | 35° / 20° |

Radial stations (linearly interpolated from root to tip):

| Station | Radius (mm) | Chord (mm) | Pitch (°) |
|---|---:|---:|---:|
| Root | 7.00 | 9.000 | 35.00 |
| 25% | 9.75 | 8.125 | 31.25 |
| 50% | 12.50 | 7.250 | 27.50 |
| 75% | 15.25 | 6.375 | 23.75 |
| Tip | 18.00 | 5.500 | 20.00 |

## Geometry assumptions

These are additions to the brief and must be documented in the module README:

1. **Coordinate frame.** Rotor axis = global +Z; rotor plane = XY; blade 0
   starts at azimuth 0° and blades are spaced 72° about +Z.
2. **Section plane.** Each airfoil section is planar at constant radius. The
   chord direction is `e_c = cos(pitch) * e_t + sin(pitch) * e_z`, where
   `e_t` is the local tangential direction. The thickness direction is
   `e_n = -sin(pitch) * e_t + cos(pitch) * e_z`. A pitch of 0° therefore lies
   in the rotor plane; 90° would be axial.
3. **Pitch axis.** The section is centered at 50% chord on the radial station
   line. This keeps the root sections from overlapping adjacent blades at the
   hub (root tangential chord ≈ 7.37 mm vs. 8.80 mm arc spacing).
4. **Root-to-hub connection.** The five design stations are at r = 7 to
   18 mm. To guarantee a volumetric union with the r = 7 mm hub, each blade
   is extended radially inward by `root_embed_mm = 1.5` mm (to r = 5.5 mm)
   using the root chord/pitch. The exposed aerodynamic root remains r = 7 mm.
5. **Hub.** Solid cylinder, radius 7 mm, axial height 8 mm, centered on z = 0
   (1 mm axial clearance to each 10 mm housing face).
6. **Trailing edge.** Closed NACA trailing edge using the `-0.1036` thickness
   coefficient. Upper and lower surfaces meet at (x/c, y/c) = (1, 0).
7. **Airfoil sampling.** Cosine spacing with 81 samples per surface by
   default; endpoints exactly 0 and 1. The closed outline is ordered as
   TE -> upper surface -> LE -> lower surface -> TE.
8. **Housing.** A 40 x 40 x 10 mm box minus a 38 mm diameter through-cylinder,
   centered on the Z axis. No mounting holes, fillets, or cosmetic details.
9. **Clearance.** Nominal radial clearance at the tip station is
   `(38 - 36) / 2 = 1.0` mm. Because each section is a plane tangent to its
   station cylinder, chordwise offsets increase the actual cylindrical
   envelope: the B0 rotor envelope is approximately 18.186 mm radius, so the
   actual envelope clearance is approximately 0.814 mm. The validator measures
   the actual maximum vertex radius of the rotor and the actual duct radius of
   the housing, reports both nominal and envelope clearance, and checks that the
   rotor/housing boolean common volume is negligible. The rotor still fits
   inside the 38 mm duct.
10. **Units.** All model dimensions are millimetres; angles in the JSON are
    degrees and converted to radians internally.

## Architecture

```
fan_autoresearch/
  __init__.py
  config.py                     # dataclasses + pure-Python validation
  configs/baseline_b0.json      # single source of truth for B0
  cad/
    airfoil.py                  # NACA 4-digit math; no FreeCAD import
    blade.py                    # station interpolation, transforms, sections
    rotor.py                    # hub + blade fusion (FreeCAD inside functions)
    housing.py                  # frame with circular duct (FreeCAD)
    generator.py                # orchestration and document creation
    freecad_runtime.py          # availability/version detection helpers
  evaluation/
    geometry_validator.py       # solid, bbox, volume, thickness checks
    clearance_validator.py      # actual radial/axial clearance + interference
    report.py                   # validation.json schema and experiment record
  scripts/
    check_environment.py
    generate_baseline.py
    validate_baseline.py
  tests/
    test_airfoil.py
    test_parameters.py
    test_geometry.py
    test_integration_freecad.py
  exports/B0/                   # generated artifacts (not hand-edited)
  experiments/B0/               # experiment record + parameter snapshot
  README.md
```

Pure modules (`config`, `airfoil`, blade section math) use only the Python
standard library. FreeCAD imports are function-local and guarded, so unit tests
run in any Python 3.11+ interpreter.

## Commands

FreeCAD environment (isolated from the notebook):

```bash
conda create -y -n fan-cad --override-channels -c conda-forge \
  "freecad=1.1.3" "python=3.11" pytest numpy matplotlib
```

The environment's plain `python` does **not** import FreeCAD by default. Put the
environment's `lib` directory on `PYTHONPATH`:

```bash
FAN_CAD_ENV=/home/omer/miniconda3/envs/fan-cad
export PYTHONPATH="$FAN_CAD_ENV/lib${PYTHONPATH:+:$PYTHONPATH}"
```

Generate and validate B0:

```bash
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/check_environment.py
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/generate_baseline.py \
  --config fan_autoresearch/configs/baseline_b0.json
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/validate_baseline.py \
  --report fan_autoresearch/exports/B0/validation.json
```

Full test suite:

```bash
"$FAN_CAD_ENV/bin/python" -m pytest fan_autoresearch/tests -v
```

Pure-Python dry run (no FreeCAD required):

```bash
python3 fan_autoresearch/scripts/generate_baseline.py --dry-run
```

`freecadcmd` imports FreeCAD without the `PYTHONPATH` workaround and can run the
generator, but it does not provide `pytest`:

```bash
"$FAN_CAD_ENV/bin/freecadcmd" fan_autoresearch/scripts/generate_baseline.py
```

## Testing strategy

- **Unit tests (stdlib only):** NACA 4412 geometry, symmetric airfoils, LE/TE
  behavior, camber/thickness extrema, cosine spacing, chord scaling, parameter
  validation, station interpolation, coordinate transforms, blade spacing.
- **Integration tests (FreeCAD):** build blade, rotor, housing; validate solids,
  bounding boxes, actual max radius, duct radius, common volume; run all
  exports; verify files are readable.
- Integration tests call `pytest.skip(..., allow_module_level=True)` or
  `unittest.skipUnless` when FreeCAD is unavailable. A skipped test is reported
  as unavailable, never as a pass.
- The generated `validation.json` distinguishes:
  - designed airfoil thickness (`max_thickness_ratio * chord`),
  - measured section thickness from generated profile coordinates,
  - 3D solid validity/volume from FreeCAD.
- No aerodynamic efficiency, noise, thrust, or manufacturing claims.

## Boundaries

- **Always:** validate the JSON before geometry; keep B0 parameters unchanged;
  preserve existing files; write artifacts atomically; run tests after each
  slice; report actual FreeCAD status.
- **Ask first:** install FreeCAD or any system package; add a dependency to the
  existing notebook environment; commit or push; overwrite a non-empty export
  directory.
- **Never:** edit the notebook or delete existing README sections; fabricate
  CAD results if FreeCAD is unavailable; claim optimization or acoustic
  performance; silently change B0; use the noise classifier to score new
  geometry.

## Success criteria

1. `baseline_b0.json` loads and validates; invalid variants are rejected with
   actionable messages.
2. NACA 4412 generator produces a closed, deterministic profile with 4% camber
   at 40% chord and 12% thickness.
3. Five blade sections are generated from the same definition with the
   documented ordering and transforms.
4. FreeCAD produces one valid, connected rotor solid (hub + 5 blades) and one
   valid housing solid.
5. Tip-station radius is 18.0 mm; actual measured rotor envelope radius is
   approximately 18.186 mm (< 19.0 mm duct radius); actual duct radius is
   19.0 mm ± 0.001; nominal tip-station clearance is 1.0 mm; actual envelope
   clearance is approximately 0.814 mm and is reported explicitly; common
   volume ≈ 0.
6. Minimum designed blade thickness at the tip is approximately 0.66 mm
   (0.659 mm measured with 81 samples) ≥ 0.6 mm.
7. `B0.FCStd`, `B0.step`, `B0.stl`, `rotor.step`, `housing.step`,
   `validation.json`, and `preview.png` exist, are non-empty, and are readable.
8. `experiments/B0/experiment.json` records the parameters, generator version,
   geometry hash, validation status, metrics, decision, and failure reason.
9. Pure tests pass without FreeCAD; integration tests either pass with actual
   FreeCAD execution or report an explicit skip.
10. Existing notebook and README content remain intact.

## Implementation outcome (2026-12-12)

M1 is implemented and verified end-to-end. All success criteria above are met.

| Result | Evidence |
|---|---|
| B0 generation | 45/45 validation checks pass |
| Full suite with FreeCAD | 75/75 tests pass (`pytest`, 160.5 s) |
| Pure suite without FreeCAD | 75 ran, 62 executed, 13 FreeCAD tests skipped |
| Geometry hash | `sha256:4b784399588b6537fb9993bc71a623c5ac99bed1cc5824b0b83816786aa3b264` |
| Rotor envelope radius | 18.1863 mm (nominal tip station 18.0 mm) |
| Envelope clearance | 0.8137 mm (nominal 1.0 mm) |
| Min measured section thickness | 0.6592 mm (nominal 0.6600 mm) |
| Artifacts | FCStd, STEP (combined/rotor/housing), STL, validation.json, experiment.json, preview.png |

Close-out: stale artifacts were regenerated with `--force` (the previous run was
archived, not deleted), the FreeCAD invocation docs were corrected, and
`.gitignore` now excludes regenerable exports and archived runs.

## Out of scope (deferred)

- LLM/autoresearch agent, candidate proposal, accept/reject loop.
- OpenFOAM/CFD, acoustics, thrust, efficiency, or motor simulation.
- Dashboard or database.
- Manufacturing tolerances, materials, fillets, mounting features, or
  structural analysis.
- Using the existing noise classifier on generated rotor geometry.

## Resolved decisions

1. **FreeCAD route:** isolated conda environment (implemented).
2. **Root embed / pitch axis:** 1.5 mm root embed and 50%-chord pitch axis
   adopted in B0; both remain documented assumptions to re-check when
   aerodynamic loading is introduced (M3).
3. **Environment:** `fan-cad`, FreeCAD 1.1.3, Python 3.11.18.
