# Spec: 2D Airfoil Aerodynamic Evaluation — Milestone 3 (V1)

Status: implemented — M3 closed 2026-12-12
Date: 2026-12-12
Sources: `PROJECT_MASTER.md`, `tasks/PROJECT_PLAN.md`, `spec/SPEC-cad-autoresearch-M2.md`
Code baseline: `cad_autoresearch` at `8c25277`

## 1. Objective

Add a **real 2D airfoil aerodynamic evaluator** that computes lift and drag for
the generated NACA sections at documented operating conditions, using the
`Evaluator` protocol defined in M2. Success is reproducible section polars with
provenance, convergence status, validation cases, and explicit limitations.

This is **not** full-fan performance. The existing classifier is still not an
evaluator. M3 does not rank candidates, choose a best design, or make acoustic
claims.

Decisions locked before this spec:

- **D12:** XFOIL via conda package, in a separate isolated environment.
- **D13:** per-station Reynolds number plus an angle-of-attack sweep; no
  pitch-to-inflow mapping until validated.

## 2. Assumptions I'm making

Correct these now or approve them with the spec:

1. `libxfoil` from conda-forge provides a usable XFOIL executable. Current
   conda-forge builds target Python 3.10, so a new env `fan-aero` with
   `python=3.10 libxfoil` is created; `fan-cad` and the notebook env are
   untouched. Source build is the fallback if the package fails.
2. The conda package provides `libxfoil.so` (C API), **not** an `xfoil` CLI.
   The evaluator calls `xfoil_specal` via `ctypes` from the isolated env and
   writes a per-point log. The CLI/subprocess route is not used.
3. Air properties at 20 °C: kinematic viscosity `ν = 1.5e-5 m²/s`. Density is
   not needed for coefficients. Other values must be configurable and recorded.
4. Reynolds number per radial station is `Re = (2π r RPM / 60) × chord / ν`.
   For B0 this is roughly 2,200 at the root and 3,500 at the tip.
5. Angle of attack is an **independent 2D sweep** from −5° to +15° in 1° steps.
   It is *not* derived from blade pitch; the pitch/airflow convention (D3)
   remains unvalidated for actual fan inflow.
6. All five design stations (root, 25%, 50%, 75%, tip) are evaluated separately.
   Station results are never aggregated into a fan-level score.
7. Low-speed incompressible assumption (Mach < 0.1); no compressibility
   correction. XFOIL `Ncrit` defaults to 9 and is recorded in every result.
8. Unconverged or failed XFOIL runs are recorded as failures, not dropped.
9. M2's `Evaluator` protocol and record schema v2 are unchanged; M3 is additive
   (new adapter, config, optional runner flag).

## 3. Tech stack and environments

- Python 3.10 evaluator environment `fan-aero`: `libxfoil` from conda-forge.
- Python 3.11 CAD environment `fan-cad` remains unchanged for geometry.
- Pure-Python adapter code runs under either interpreter; the XFOIL subprocess
  is only invoked in integration tests or real runs.
- Existing dependencies: M2 engine, stdlib, pytest/unittest. No new web/DB
  dependencies.

## 4. Commands

Create the evaluator environment once (approval granted by D12):

```bash
conda create -y -n fan-aero --override-channels -c conda-forge \
  "python=3.10" libxfoil
conda run -n fan-aero python -c \
  "from cad_autoresearch.aero.xfoil_lib import library_path; print(library_path())"
```

If that package cannot be used, build XFOIL from source into
`cad_autoresearch/tools/xfoil/` and record the exact revision in provenance.

Generate the section coordinates and run the evaluator on B0:

```bash
# Pure coordinate + Reynolds calculation, no XFOIL:
PYTHONPATH=. python3 cad_autoresearch/scripts/run_aero.py --dry-run

# Real evaluation (writes logs/polars under the artifacts directory):
conda run -n fan-aero python cad_autoresearch/scripts/run_aero.py \
  --config cad_autoresearch/configs/baseline_b0.json \
  --output-dir cad_autoresearch/experiments/aero/B0

# Evaluate an existing M2 campaign with the aero evaluator:
conda run -n fan-aero python cad_autoresearch/scripts/run_campaign.py \
  --campaign C1 --evaluator xfoil-2d
```

Tests:

```bash
PYTHONPATH=. python3 -m unittest discover -s cad_autoresearch/tests -p 'test_*.py'
conda run -n fan-aero python -m unittest cad_autoresearch.tests.test_integration_xfoil -v
```

`--dry-run` must never invoke XFOIL and must emit deterministic Re/AoA values
and coordinate-file hashes.

## 5. Project structure

```
cad_autoresearch/
  aero/
    __init__.py
    conditions.py              # Re, AoA sweep, air properties (pure)
    xfoil_adapter.py           # Evaluator implementation
    xfoil_lib.py               # ctypes bridge to libxfoil.so
    coordinates.py             # write .dat section files from FanConfig
  configs/aero_b0.json         # operating conditions (defaults from this spec)
  scripts/run_aero.py          # single-design evaluator CLI
  scripts/run_campaign.py      # add --evaluator flag (M2 file, additive)
  experiments/aero/            # generated aero artifacts (git-ignored)
  tests/
    test_aero_conditions.py    # pure
    test_xfoil_adapter.py      # pure with fake XFOIL runner
    test_integration_xfoil.py  # real XFOIL, skips clearly if unavailable
```

## 6. Evaluator contract implementation

`XfoilEvaluator` implements the M2 protocol:

```python
class XfoilEvaluator:
    name = "xfoil-2d"
    version = "0.1.0"
    protocol_version = "evaluator-v1"

    def evaluate(self, config: FanConfig, artifacts_dir: str | Path) -> EvaluationResult:
        ...
```

Behavior:

1. Build one `AirfoilProfile` per design station using M2's
   `generate_parametric_profile()` with the config's explicit airfoil
   parameters. Write cosine-spaced coordinates as XFOIL `.dat` files into
   `artifacts_dir`.
2. Compute station Reynolds numbers from `conditions.py`; write an operating
   conditions JSON next to the coordinates.
3. For each station and each AoA in the sweep, call `xfoil_specal` through
   `libxfoil.so` to obtain `CL`, `CD`, `CM` and a convergence flag. Write a
   per-point log with settings and result.
4. Convert outputs to `EvaluationResult`:
   - `status = "pass"` only if all requested points converged and validation
     checks passed; otherwise `"fail"`.
   - `measurements` contains structured station polars and a summary
     (`CLmax`, stall angle, `CDmin`, `(L/D)max`) per station.
   - `checks` records geometry-coordinate validity, convergence, and
     reference-case agreement.
   - `limitations` includes the 2D-only and no-fan-performance statement.
   - `failure_reason` lists failed check IDs and unconverged points.
   - `provenance` records the `libxfoil.so` path, env name, Python version,
     `Ncrit`, ν, Re/AoA settings, station file hashes, and convergence status.
5. The evaluator never decides campaign decisions directly; the runner maps
   `status` to M2's valid/invalid rule.

`--evaluator xfoil-2d` in `run_campaign.py` selects this adapter instead of
`GeometryEvaluator`. Geometry validation remains a separate prerequisite.

## 7. Validation strategy

- **Coordinate check:** generated `.dat` profile reproduces the NACA
  max-camber/thickness geometry from M1 golden tests.
- **Symmetry check:** NACA 0012 gives `CL ≈ 0` at α = 0° within a documented
  tolerance.
- **Reference check:** compare one published NACA 4412 polar at a documented
  Reynolds number with XFOIL output. If no trustworthy reference is available,
  record that explicitly and rely on convergence/grid checks instead — do not
  invent a tolerance.
- **Convergence check:** vary XFOIL iteration limit or panel count and show the
  reported coefficients are stable within a stated band.
- **Failure preservation:** unconverged runs and parse failures are written to
  the log and into `EvaluationResult.failure_reason`.

Pure tests use a fake XFOIL subprocess that returns canned polar text. Real
XFOIL integration tests skip with an explicit message when `fan-aero`/XFOIL is
unavailable; a skip is not a pass.

## 8. Code style

Follow existing conventions: snake_case, frozen dataclasses for value objects,
stdlib-only pure modules, function-local external-process imports, atomic JSON
writes via `write_json_atomic()`, and no hardcoded B0 values outside the config.

Example shape:

```python
conditions = station_conditions(config, nu=1.5e-5)
result = evaluator.evaluate(config, artifacts_dir)
assert "stations" in result.measurements
assert all("no full-fan performance" in item for item in result.limitations)
```

## 9. Boundaries

**Always:** validate JSON before geometry; write coordinates and logs before
parsing; record tool versions and settings; preserve failures; run tests after
each slice; report actual XFOIL status.

**Ask first:** install or build XFOIL; add dependencies to the notebook or
`fan-cad` env; change the evaluator protocol; change B0 geometry or operating
conditions after approval; push to a remote.

**Never:** edit the notebook; fabricate XFOIL results; claim full-fan
performance; aggregate 2D section results into a fan score; use the classifier
as an evaluator; promote a candidate without an evaluator verdict; collapse M3
into M4.

## 10. Success criteria

1. `fan-aero` env with XFOIL works, or the source-build fallback is recorded.
2. `run_aero.py --dry-run` emits deterministic Re and AoA values and coordinate
   hashes without invoking XFOIL.
3. B0 station Re values are approximately 2,200 (root) to 3,500 (tip), with the
   exact formula and ν documented.
4. Five station `.dat` files are generated from explicit airfoil parameters.
5. `XfoilEvaluator` satisfies the M2 `Evaluator` protocol and returns
   `EvaluationResult` with polars, provenance, checks, limitations, and failure
   reasons.
6. Validation cases pass or their limitations are explicitly recorded; no
   reference data is invented.
7. Unconverged XFOIL runs are preserved as failures.
8. `--evaluator xfoil-2d` runs on at least one M2 campaign candidate without
   changing the store schema.
9. Pure tests pass without XFOIL; integration tests pass or skip honestly.
10. No CFD, acoustics, LLM, database, dashboard, performance ranking, or
    classifier evaluation was added.

## Implementation outcome (2026-12-12)

M3 is implemented and verified. All success criteria above are met.

| Result | Evidence |
|---|---|
| Full suite | 155 passed, 6 subtests passed (`pytest`, 331.1 s) |
| Isolated env | `fan-aero` with Python 3.10.22 and conda-forge `libxfoil` 1.0 |
| Real evaluation | B0: 5 stations × 21 AoA points generated through `libxfoil.so` |
| Geometry validation | Pass — max camber 0.039999, thickness 0.119852 |
| Symmetry validation | Pass — NACA 0012 at α=0 gives CL ≈ −1.2e−7 |
| Convergence | 1 point fails (`s03`, α=1°) and is preserved as a failure |
| Reference check | Explicitly skipped: no trusted low-Re reference bundled |
| Evaluator selection | `--evaluator xfoil-2d` works; M2 store schema unchanged |

The failure at very low Reynolds number is honest evidence of XFOIL's limits in
this regime; no values were fabricated and no fan-level claim was made.

## 11. Out of scope (deferred)

- Full-fan CFD and fan curves (M4).
- Acoustic evaluation (conditional M4A).
- Agent hypotheses and autonomous campaigns (M5/M6).
- Production dashboard (M7); the M2 prototype may display new metrics as data.
- Structural/manufacturing validation and final design approval (M7).
- Changing B0 parameters or adding CAD features.

## 12. Open questions

1. Confirm the isolated `fan-aero` env with Python 3.10 + `libxfoil` is
   acceptable; it is separate from `fan-cad` and the notebook env.
2. If no trustworthy low-Re NACA 4412 reference is available, accept
   convergence/symmetry/geometric validation in place of a numeric reference
   tolerance.
3. Confirm the AoA sweep range −5°…+15° at 1° steps (recommended), or specify
   a different range/step before implementation.
