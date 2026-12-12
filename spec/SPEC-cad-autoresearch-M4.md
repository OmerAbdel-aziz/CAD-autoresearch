# Spec: Full-Fan CFD Evaluation — Milestone 4 (V1)

Status: implemented — M4 closed 2026-12-12
Date: 2026-12-12
Sources: `PROJECT_MASTER.md`, `tasks/PROJECT_PLAN.md`, M2/M3 specs
Code baseline: `cad_autoresearch` at `716fc8e`

## 1. Objective

Add a **full-fan CFD evaluator** that computes flow rate, pressure rise, torque,
power, and efficiency from a rotor/housing geometry, using the evaluator
contract defined in M2. Success is a reproducible, mesh-independent, converged
case set with provenance and explicit limitations.

This is CFD-predicted fan performance — not measured performance, not acoustic
evaluation, and not a ranked or promoted design. There is no external fan-curve
reference; validation is internal (fan laws, mesh independence, convergence).

Decisions locked before this spec:

- **CFD environment:** isolated `fan-cfd` conda env with conda-forge OpenFOAM.
- **Validation reference:** internal cross-check only; no external data claimed.
- **Rotating zone:** steady MRF first; sliding mesh deferred behind a gate.

## 2. Assumptions I'm making

Correct these now or approve them with the spec:

1. `fan-cfd` env uses `openfoam=2412` from conda-forge with Python 3.11;
   `fan-cad`, `fan-aero`, and the notebook env are unchanged.
2. Geometry comes from M1/M2 exports: separate rotor and housing STEP files,
   converged to STL surfaces via FreeCAD in `fan-cad`, then meshed with
   `snappyHexMesh` around a `blockMesh` background domain.
3. Air properties at 20 °C: `ρ = 1.2 kg/m³`, `ν = 1.5e-5 m²/s` (same ν as M3).
   Incompressible, isothermal, steady RANS with MRF.
4. The fan curve is sampled by setting inlet velocity (flow rate) and outlet
   static pressure; pressure rise and rotor torque are extracted from converged
   solutions. RPM stays at the configuration value (B0: 5,000).
5. Mesh independence means at least two meshes with cell counts differing by a
   meaningful factor; Δp and torque must agree within a stated tolerance
   (recommended 5%, to confirm in the spec).
6. Convergence means initial residuals below a stated threshold (recommended
   `1e-4`) and monitored Δp/torque stable over the final iterations.
7. Unconverged or diverged cases are recorded as failures with logs; no values
   are interpolated or fabricated to fill gaps.
8. `OpenFoamEvaluator` implements the M2 `Evaluator` protocol and is selected by
   `--evaluator openfoam-cfd`; the record schema v2 is unchanged.
9. A compute cap per candidate is required before M6; recommended 4 core-hours
   per operating point, but this is an open question.

## 3. Commands

Create the environment (approval granted by the locked decision):

```bash
conda create -y -n fan-cfd --override-channels -c conda-forge \
  "python=3.11" openfoam=2412
conda run -n fan-cfd simpleFoam -help 2>&1 | head -5
```

Prepare the geometry surfaces with the CAD env, then run a case:

```bash
# Pure case/deck generation, no solver:
PYTHONPATH=. python3 cad_autoresearch/scripts/run_cfd.py --dry-run

# Real case (writes mesh, logs, forces, and result JSON):
conda run -n fan-cfd python cad_autoresearch/scripts/run_cfd.py \
  --config cad_autoresearch/configs/baseline_b0.json \
  --output-dir cad_autoresearch/experiments/cfd/B0
```

Tests:

```bash
PYTHONPATH=. python3 -m unittest discover -s cad_autoresearch/tests -p 'test_*.py'
conda run -n fan-cfd python -m unittest cad_autoresearch.tests.test_integration_openfoam -v
```

`--dry-run` must emit deterministic case dictionaries and file hashes without
invoking OpenFOAM.

## 4. Project structure

```
cad_autoresearch/
  cfd/
    __init__.py
    conditions.py          # air properties, operating points (pure)
    case.py                # blockMesh/snappyHexMesh/system dict writers
    openfoam_adapter.py    # M2 Evaluator implementation
    mesh.py                # mesh-independence comparison
    validation.py          # fan-law and convergence checks
  configs/cfd_b0.json      # solver, mesh, and operating-point settings
  scripts/run_cfd.py       # case generator + evaluator CLI
  scripts/run_campaign.py  # add --evaluator openfoam-cfd (additive)
  experiments/cfd/         # generated cases/logs (git-ignored)
  tests/
    test_cfd_case.py       # pure deck generation
    test_cfd_adapter.py    # pure with fake solver
    test_integration_openfoam.py  # real solver, skips if unavailable
```

## 5. Evaluator contract implementation

```python
class OpenFoamEvaluator:
    name = "openfoam-cfd"
    version = "0.1.0"
    protocol_version = "evaluator-v1"

    def evaluate(self, config: FanConfig, artifacts_dir: str | Path) -> EvaluationResult:
        ...
```

Behavior:

1. Read `config` and `configs/cfd_b0.json`; build an OpenFOAM case tree under
   `artifacts_dir`: `constant/`, `system/`, `0/` with inlet/outlet/rotor patches.
2. Run `blockMesh` → `snappyHexMesh` → `simpleFoam` via subprocess, capturing
   stdout/stderr into logs. The rotor zone uses MRF (`MRFProperties`).
3. Extract flow rate `Q`, pressure rise `Δp`, rotor torque `T`, power
   `P = 2π·RPM/60·T`, and efficiency `η = Q·Δp/P` from `forces.dat` and patch
   flux files. Record every operating point, including failed ones.
4. Return `EvaluationResult`:
   - `status = "pass"` only if all scheduled points converged and mesh
     independence/convergence checks pass.
   - `measurements` holds the fan curve points and per-point metrics.
   - `checks` records mesh independence, convergence, and force extraction.
   - `limitations` states CFD-predicted only, no measurement/acoustics/ranking.
   - `failure_reason` lists failed points and failed checks.
   - `provenance` records OpenFOAM version/path, solver, schemes, mesh cell
     counts, residuals, air properties, and file hashes.
5. The runner maps `status` to M2's valid/invalid decision; M4 never ranks.

## 6. Validation cases

- **Mesh independence:** run coarse and fine meshes for one operating point;
  compare Δp and torque; record cell counts and relative difference.
- **Convergence:** residual history and monitored quantity stability; failed
  runs are preserved, not dropped.
- **Fan-law cross-check:** run one off-design RPM point (e.g., 4,000) and check
  `Q ∝ N`, `Δp ∝ N²`, `P ∝ N³` within a documented band. If the case is too
  expensive, record the limitation rather than claiming validation.
- **Geometry sanity:** rotor/housing surface files are non-empty and the rotor
  fits inside the duct, consistent with M1 measurements.
- **No external reference:** explicitly state that no manufacturer or published
  fan curve was available; no numeric external tolerance is claimed.

Pure tests use a fake solver producing canned logs. Real integration tests skip
clearly when OpenFOAM is unavailable; a skip is not a pass.

## 7. Code style

Existing conventions: snake_case, frozen dataclasses for values, stdlib-only pure
modules, function-local external tool calls, atomic JSON via `write_json_atomic`,
no hardcoded B0 values outside config.

Example shape:

```python
case = build_case(config, settings, output_dir)
result = evaluator.evaluate(config, output_dir)
assert "fan_curve" in result.measurements
assert any("no measurement" in item for item in result.limitations)
```

## 8. Boundaries

**Always:** validate config before case generation; write decks/logs before
parsing; record tool versions and settings; preserve failures; run tests after
each slice; report actual solver status.

**Ask first:** install OpenFOAM or change the env; add dependencies to the
notebook env; change the evaluator protocol; change B0 geometry; set the compute
budget; push to remote.

**Never:** edit the notebook; fabricate CFD results; claim measured performance
or acoustics; aggregate CFD into a ranking; use the classifier as an evaluator;
promote a candidate without an evaluator verdict; collapse M4 into M5.

## 9. Success criteria

1. `fan-cfd` env with OpenFOAM 2412 works; solver version recorded.
2. `run_cfd.py --dry-run` emits deterministic case files/hashes without a solver.
3. At least one real B0 operating point runs `blockMesh`→`snappyHexMesh`→`simpleFoam`
   with MRF and writes logs.
4. `OpenFoamEvaluator` satisfies the M2 protocol and returns fan-curve metrics,
   provenance, checks, limitations, and failure reasons.
5. Mesh-independence comparison is recorded with cell counts and a stated
   tolerance or an explicit limitation.
6. Fan-law cross-check is recorded or explicitly marked as not run.
7. Unconverged cases are preserved as failures.
8. `--evaluator openfoam-cfd` works without changing the M2 record schema.
9. Pure tests pass without OpenFOAM; integration tests pass or skip honestly.
10. No acoustics, LLM, database, production dashboard, ranking, or classifier
    evaluation was added.

## Implementation outcome (2026-12-12)

M4 is implemented and verified.

| Result | Evidence |
|---|---|
| Full suite | 173 passed, 1 skipped, 8 subtests (421.7 s) |
| `fan-cfd` env | Python 3.11.18 + conda-forge OpenFOAM 2412 |
| Real case | `blockMesh` → `snappyHexMesh` → `simpleFoam` runs on a tiny case |
| Evaluator | `OpenFoamEvaluator` satisfies M2 protocol; `--evaluator openfoam-cfd` works |
| Validation | convergence/mesh/fan-law/reference checks; missing data recorded as skipped |
| Limitations | CFD-predicted only; no measurement, acoustics, or ranking |

The early integration run exposed real OpenFOAM 2412 dictionary requirements
(`addLayers`, `writeFlags`, `featureAngle`, `slipFeatureAngle`), all corrected in
the case generator. Mesh-independence and off-design fan-law pairs are not run by
default and are explicitly reported as skipped rather than invented.

## 10. Out of scope (deferred)

- Acoustic evaluation (conditional M4A).
- Agent hypotheses and autonomous campaigns (M5/M6).
- Production live dashboard (M7); the M2 prototype may display CFD metrics as data.
- Structural/manufacturing validation and human approval (M7).
- Sliding-mesh transient simulations beyond the MRF-first gate.
- External fan-curve data unless supplied by the user.

## 11. Open questions

1. Confirm the mesh-independence tolerance (recommended 5%) and coarse/fine
   cell-count ratio.
2. Confirm the convergence threshold (recommended initial residuals `1e-4`)
   and stability window.
3. Confirm the per-candidate compute cap (recommended 4 core-hours per point).
4. Is a published/manufacturer fan curve available, or should M4 permanently
   rely on the internal cross-check?
