# fan_autoresearch — parametric fan CAD foundation

This package is the **main project** in this repository: an autonomous fan
design research system. The earlier `airfoil_classification.ipynb` was a
standalone, built-and-tested component and a step toward this full system; it is
preserved and untouched. The classifier is **not** a geometry evaluator, and its
environment, data, and model are not modified.

## Milestone 1 status

Milestone 1 generates and validates the baseline **B0**:

```
baseline_b0.json
  -> validated parameters
  -> NACA 4412 sections
  -> 5-blade rotor + hub
  -> 40 x 40 x 10 mm housing with a 38 mm duct
  -> FreeCAD geometry + clearance validation
  -> FCStd / STEP / STL / validation.json / preview.png
```

The classifier is **not** an aerodynamic evaluator. Nothing in this module
claims that B0 is quiet, efficient, optimized, or manufacturable.

## Milestone 2 status

M2 adds the deterministic geometry-only experiment engine:

- machine-readable design space (`configs/design_space_b0.json`);
- authoritative config mutation with derived designation and stations;
- file-based experiment store with lineage, query, resume, and archives;
- replaceable evaluator protocol with a geometry adapter;
- OFAT campaign runner (B0 + 7 parameters × low/high = 15 points);
- local FastAPI dashboard prototype.

The full campaign produced 11 valid, 3 config-invalid, and 0 CAD failures.
All results are geometry-only: **no aerodynamic or acoustic ranking** was made.

```bash
FAN_CAD_ENV=/home/omer/miniconda3/envs/fan-cad
export PYTHONPATH="$FAN_CAD_ENV/lib"

# Preview the 15 planned points without FreeCAD:
python3 fan_autoresearch/scripts/run_campaign.py --dry-run

# Run a campaign:
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/run_campaign.py --campaign C1

# Resume an interrupted campaign (completed/failed records are skipped):
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/run_campaign.py --campaign C1 --resume

# Archive and rerun:
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/run_campaign.py --campaign C1 --force

# Local dashboard prototype:
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/serve_dashboard.py --port 8765
```

Records live under `experiments/<campaign>/`, CAD artifacts under
`exports/<experiment-id>/`, and the campaign summary at
`experiments/<campaign>/report.json`. The dashboard calls the same runner/store
API that the CLI uses, serves each candidate's rendered CAD preview inline, and
offers STEP / STL / FCStd / validation downloads through `/api/files/...`.
FastAPI, uvicorn, and httpx are installed only in the isolated CAD environment.

## Milestone 3 status

M3 adds a real 2D airfoil evaluator built on the M2 evaluator protocol:

- isolated `fan-aero` env (Python 3.10 + conda-forge `libxfoil`);
- per-station Reynolds numbers from RPM/radius/chord and an AoA sweep;
- chord-normalized XFOIL coordinate files, called through `libxfoil.so`;
- station polars (`CL`, `CD`, `CM`, `CLmax`, stall angle) with provenance;
- 2D-only limitation — no fan-level performance or ranking.

```bash
conda create -y -n fan-aero --override-channels -c conda-forge \
  "python=3.10" libxfoil

# Pure preparation, no XFOIL:
python3 fan_autoresearch/scripts/run_aero.py --dry-run

# Real single-design evaluation:
conda run -n fan-aero python fan_autoresearch/scripts/run_aero.py \
  --config fan_autoresearch/configs/baseline_b0.json

# Real libxfoil smoke test:
conda run -n fan-aero python -m unittest \
  fan_autoresearch.tests.test_integration_xfoil -v
```

Note: the conda package provides a library (`libxfoil.so`), not an `xfoil`
command-line program; evaluation uses its C API via `ctypes`.

M3 verification: geometry and symmetry checks pass; one very-low-Re point fails
to converge and is preserved as a failure; no trusted low-Re reference polar was
bundled, so no numeric reference tolerance is claimed. Results are 2D only — no
fan-level performance or ranking.

## Earlier standalone component (preserved)

- `airfoil_classification.ipynb` is untouched.
- The classifier environment is not modified.
- All new code lives under `fan_autoresearch/`.
- Generated experiments never overwrite a non-empty directory without
  `--force`, which archives the previous output first.

## Environment

FreeCAD is not assumed to be importable by the system Python. The recommended
runtime is an isolated conda environment:

```bash
conda create -y -n fan-cad --override-channels -c conda-forge \
  "freecad=1.1.3" "python=3.11" pytest numpy matplotlib
```

Check what is available:

```bash
python3 fan_autoresearch/scripts/check_environment.py
```

The conda environment's plain `python` does **not** import FreeCAD by default.
Put the environment's `lib` directory on `PYTHONPATH`:

```bash
# Verified CAD environment on this machine; adjust if yours differs.
FAN_CAD_ENV=/home/omer/miniconda3/envs/fan-cad
export PYTHONPATH="$FAN_CAD_ENV/lib${PYTHONPATH:+:$PYTHONPATH}"

"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/check_environment.py
```

`freecadcmd` imports FreeCAD without the `PYTHONPATH` workaround and can run the
generator, but it does not provide `pytest`:

```bash
"$FAN_CAD_ENV/bin/freecadcmd" fan_autoresearch/scripts/generate_baseline.py
```

The scripts add the repository root to `sys.path`, so they can be launched from
the repository root or by absolute path.

## Commands

### Pure-Python dry run (no FreeCAD)

```bash
python3 fan_autoresearch/scripts/generate_baseline.py --dry-run
```

This validates the JSON, generates the airfoil sections, and prints station,
envelope, clearance, thickness, and root-gap statistics. It does not create CAD
files.

### Generate B0

```bash
FAN_CAD_ENV=/home/omer/miniconda3/envs/fan-cad
PYTHONPATH="$FAN_CAD_ENV/lib" \
  "$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/generate_baseline.py \
  --config fan_autoresearch/configs/baseline_b0.json
```

Default output:

```
fan_autoresearch/exports/B0/
├── B0.FCStd
├── B0.step
├── B0.stl
├── rotor.step
├── housing.step
├── validation.json
├── experiment.json
└── preview.png
```

The experiment record is also written to
`fan_autoresearch/experiments/B0/experiment.json`.

To regenerate and preserve the previous run:

```bash
FAN_CAD_ENV=/home/omer/miniconda3/envs/fan-cad
PYTHONPATH="$FAN_CAD_ENV/lib" \
  "$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/generate_baseline.py --force
```

The old export directory is renamed to `B0.backup.<UTC timestamp>`; nothing is
deleted.

### Inspect validation

```bash
FAN_CAD_ENV=/home/omer/miniconda3/envs/fan-cad
PYTHONPATH="$FAN_CAD_ENV/lib" \
  "$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/validate_baseline.py \
  --report fan_autoresearch/exports/B0/validation.json
```

Add `--json` for the full report or `--failed-only` to focus on failures.

### Tests

```bash
# Pure tests work with any Python 3.11+; CAD tests skip clearly.
PYTHONPATH=. python3 -m unittest discover -s fan_autoresearch/tests -v

# Full run with FreeCAD (75 tests, ~2.5 minutes on the reference machine):
FAN_CAD_ENV=/home/omer/miniconda3/envs/fan-cad
PYTHONPATH="$FAN_CAD_ENV/lib" \
  "$FAN_CAD_ENV/bin/python" -m pytest fan_autoresearch/tests -v
```

A skipped CAD test means FreeCAD was **not executed**. It is not a pass.

## Configuration

`configs/baseline_b0.json` is the single source of truth. The loader validates:

- required fields and JSON types;
- finite numeric ranges;
- NACA designation consistency;
- frame, duct, rotor, and hub dimensional consistency;
- blade count and station-count consistency;
- linear interpolation of the five radial stations;
- nominal tip clearance;
- minimum designed section thickness;
- root-section spacing and axial clearance.

Invalid configurations raise `ConfigError` with field paths. The CAD generator
reads values from the configuration; baseline values are not hardcoded in the
geometry code.

## Geometry conventions

- Rotor axis: global **+Z**; rotor plane: **XY**.
- Blade 0 starts at azimuth 0°; five blades are spaced 72°.
- Each airfoil section is planar and tangent to its station cylinder.
- Pitch is measured from the rotor plane:
  - `e_c = cos(pitch) * e_t + sin(pitch) * e_z`
  - `e_n = -sin(pitch) * e_t + cos(pitch) * e_z`
  - pitch 0° = chord tangential; pitch 90° would be axial.
- The airfoil is centered at 50% chord on the radial station line. This keeps
  adjacent root sections from overlapping.
- The five design stations run from r = 7 mm to r = 18 mm.
- Each blade is extended 1.5 mm radially inward (to r = 5.5 mm) using the root
  chord/pitch, guaranteeing a volumetric union with the r = 7 mm hub. The
  exposed aerodynamic root remains r = 7 mm.
- Hub: 7 mm radius, 8 mm axial height, centered on z = 0.
- Housing: 40 x 40 x 10 mm box minus a 38 mm through-cylinder; no mounting
  details.
- NACA trailing edge is closed (`-0.1036` thickness coefficient).
- 81 cosine-spaced samples per surface by default.

### Important measured finding: nominal vs. envelope clearance

The nominal **tip-station** clearance is exactly 1.0 mm
(`19.0 - 18.0`). However, a planar section at r = 18 is tangent to the tip
cylinder; chordwise offsets increase the actual cylindrical radius. The B0
rotor envelope is approximately **18.186 mm** radius, so the actual envelope
clearance is approximately **0.814 mm**. The rotor still fits inside the 38 mm
duct. Both values are measured and reported; B0 is not silently altered.

## Validation semantics

`validation.json` contains explicit pass/fail checks and measurements:

- configuration declarations;
- rotor/housing BRep validity;
- one connected rotor solid and one housing solid;
- measured housing bounding box;
- measured duct radius from cylindrical faces;
- measured rotor envelope radius;
- nominal and actual clearance;
- rotor axial fit inside the housing depth;
- rotor/housing boolean common volume;
- minimum designed section thickness;
- artifact existence, STEP header, STL triangle count, FCStd contents, PNG
  signature.

Blade thickness is the designed airfoil-section thickness measured from
generated coordinates. It is not a full medial-axis thickness measurement of
the 3D solid; this limitation is recorded in every report.

## Exports

| File | Meaning |
|---|---|
| `B0.FCStd` | Native FreeCAD document with separate Rotor and Housing objects |
| `B0.step` | STEP containing rotor + housing |
| `B0.stl` | Binary STL of the combined tessellation |
| `rotor.step` | Rotor only |
| `housing.step` | Housing only |
| `validation.json` | Measured checks, values, limitations |
| `experiment.json` | Experiment record with parameters, hash, status, decision |
| `preview.png` | Matplotlib render of the actual FreeCAD tessellation |

The preview is generated from the same shapes that are exported, not from the
input JSON.

## Known limitations

- Geometry-only: no CFD, acoustics, thrust, efficiency, torque, or motor
  simulation.
- NACA 4412 is a baseline, not an optimized fan airfoil.
- The actual envelope clearance is ~0.814 mm, not 1.0 mm, due to tip chord
  sweep. The nominal 1.0 mm figure is at the tip station.
- Blade thickness is section-based, not a full 3D medial-axis measurement.
- The classifier's noise predictions are not valid evidence for new rotor
  geometry.
- The housing is intentionally simplified and is not manufacturing-ready.
- FreeCAD export details can vary by version; the report records the version
  used.
