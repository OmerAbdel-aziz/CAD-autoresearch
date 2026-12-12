# Implementation Plan: CAD-autoresearch CAD Foundation (Milestone 1)

Source spec: `spec/SPEC-cad-autoresearch-M1.md`
Status: complete — M1 closed 2026-12-12 (75/75 tests with FreeCAD; 45/45 validation checks).

## Overview

Add a self-contained `cad_autoresearch/` package that turns the B0 JSON
configuration into validated NACA 4412 sections, a five-blade rotor with hub, a
simplified square housing, FreeCAD geometry validation, and reproducible CAD
exports. The existing notebook and README stay untouched except for an appended
pointer to the new module.

## Architecture decisions

- **Separate package, zero changes to the ML path.** The notebook remains the
  project entry point for classification. CAD code imports only its own package.
- **Pure geometry first, FreeCAD second.** NACA math and blade transforms are
  plain Python; FreeCAD is only imported inside CAD construction/validation
  functions. This makes most tests runnable without a CAD engine.
- **JSON is the only parameter source.** A dataclass loader validates required
  fields, types, ranges, dimensional consistency, station interpolation, and
  blade-count/spacing constraints. No baseline constants in CAD code.
- **Single connected rotor.** Hub cylinder plus five lofted blades, with a
  1.5 mm internal root embed to guarantee volumetric overlap. Validate one
  solid after fusion; fail loudly if fusion yields a compound.
- **Actual measurements, not JSON trust.** Validation reads shape vertices,
  cylindrical faces, volumes, and boolean common volumes from FreeCAD.
- **Isolated CAD runtime.** A conda-forge environment (`fan-cad`) supplies
  FreeCAD, pytest, numpy, and matplotlib. The notebook environment is not
  modified.
- **Preview from tessellation.** Render the actual FreeCAD tessellation with
  matplotlib (Agg backend) rather than claiming a screenshot. The preview is
  generated from the same shapes that are exported.
- **Artifact preservation.** Generation refuses to overwrite a non-empty B0
  export unless the caller explicitly requests an archive-and-regenerate.

## Task list

### Phase 0: Assessment and planning artifacts

- [x] Task 0: Record repository assessment, spec, plan, and todo list.
  - Acceptance: Existing files unchanged; spec and plan committed to the
    working tree only (no git commit).
  - Verify: `git status` shows only new `spec/` and `tasks/` files.
  - Files: `spec/SPEC-cad-autoresearch-M1.md`, `tasks/plan-M1.md`,
    `tasks/todo-M1.md`.

### Phase 1: Environment and pure-Python foundation

- [x] Task 1: Implement `check_environment.py` and `freecad_runtime.py`.
  - Acceptance: Reports WSL, distro, Python, FreeCAD binaries, module import,
    WSLg/display, and recommended install command; works without FreeCAD.
  - Verify: `python3 .../check_environment.py` and `--json`.
  - Files: `cad_autoresearch/scripts/check_environment.py`,
    `cad_autoresearch/cad/freecad_runtime.py`.

- [x] Task 2: Implement B0 JSON + parameter loader/validator.
  - Acceptance: Required fields, finite numeric ranges, blade count, frame/duct/
    rotor/hub consistency, station interpolation, tip clearance, and minimum
    thickness are checked; invalid configs raise `ConfigError` with field paths.
  - Verify: `test_parameters.py`.
  - Files: `cad_autoresearch/config.py`,
    `cad_autoresearch/configs/baseline_b0.json`,
    `cad_autoresearch/tests/test_parameters.py`.

- [x] Task 3: Implement NACA 4-digit airfoil generator.
  - Acceptance: NACA 4412, symmetric 0012, LE/TE behavior, closed TE, cosine
    spacing, chord scaling, deterministic duplicate-free outline.
  - Verify: `test_airfoil.py`.
  - Files: `cad_autoresearch/cad/airfoil.py`,
    `cad_autoresearch/tests/test_airfoil.py`.

- [x] Task 4: Implement radial stations and blade section transforms.
  - Acceptance: Five stations interpolate exactly; every section point has
    constant radius; pitch mapping matches the documented basis; five blades
    are spaced 72°; section point counts/order are identical.
  - Verify: `test_geometry.py` (pure tests).
  - Files: `cad_autoresearch/cad/blade.py`,
    `cad_autoresearch/tests/test_geometry.py`.

### Checkpoint A: Pure foundation

- [x] `pytest` pure tests pass without FreeCAD.
- [x] `generate_baseline.py --dry-run` prints deterministic station/profile
  summaries and exits 0.
- [x] Review with human before CAD construction.

### Phase 2: FreeCAD construction

- [x] Task 5: Build blade solid via robust loft with failure diagnostics.
  - Acceptance: One valid solid per blade; consistent section orientation;
    loft failure names the station; fallback strategy documented.
  - Verify: integration test builds a blade and checks `isValid()`, volume > 0.
  - Files: `cad_autoresearch/cad/blade.py`, integration tests.

- [x] Task 6: Build hub + fuse five blades into one rotor.
  - Acceptance: Five identical blades; one connected valid solid; rotor axis
    +Z; volume and max radius measured.
  - Verify: integration test.
  - Files: `cad_autoresearch/cad/rotor.py`, integration tests.

- [x] Task 7: Build simplified housing.
  - Acceptance: 40 x 40 x 10 mm box minus 38 mm through-hole; one valid solid;
    duct radius measured from cylindrical face.
  - Verify: integration test.
  - Files: `cad_autoresearch/cad/housing.py`, integration tests.

### Checkpoint B: FreeCAD geometry

- [x] Blade/rotor/housing solids are valid.
- [x] Rotor is one connected solid; housing is one solid.
- [x] Actual max radius/duct radius/clearance are measured.
- [x] No rotor/housing interference.

### Phase 3: Validation and exports

- [x] Task 8: Implement geometry and clearance validators + report schema.
  - Acceptance: Config, solid, bbox, volume, thickness, clearance, interference
    checks produce structured pass/fail entries with measured values.
  - Verify: integration test on B0.
  - Files: `cad_autoresearch/evaluation/*.py`.

- [x] Task 9: Implement generator orchestration and exports.
  - Acceptance: FCStd, STEP (assembly + separate), STL, validation.json,
    preview.png, experiment record; every file verified readable/non-empty.
  - Verify: integration test and `validate_baseline.py`.
  - Files: `cad_autoresearch/cad/generator.py`,
    `cad_autoresearch/scripts/generate_baseline.py`,
    `cad_autoresearch/scripts/validate_baseline.py`,
    `cad_autoresearch/evaluation/report.py`.

- [x] Task 10: Add experiment metadata foundation.
  - Acceptance: `experiments/B0/experiment.json` has experiment id, parent,
    hypothesis, parameters, generator version, geometry hash, solver config,
    validation status, metrics, decision, failure reason.
  - Verify: integration test reads and asserts fields.
  - Files: `cad_autoresearch/experiments/B0/experiment.json`,
    `cad_autoresearch/evaluation/report.py`.

### Checkpoint C: End-to-end B0

- [x] All required exports exist and are readable.
- [x] Validation report passes.
- [x] Preview renders actual geometry.
- [x] Reproducible second run produces the same geometry hash.

### Phase 4: Documentation and review

- [x] Task 11: Write `cad_autoresearch/README.md` and append a short pointer to
  the existing root README.
  - Acceptance: WSL/conda install, generation, validation, test commands,
    assumptions, limitations, and export locations documented.
  - Verify: Follow the documented commands from a clean shell.
  - Files: `cad_autoresearch/README.md`, `README.md` (append only).

- [x] Task 12: Review, run full test suite, inspect exports, report limitations.
  - Acceptance: No hidden failures; skipped FreeCAD tests are labeled
    unavailable; final report includes measured values and honest gaps.
  - Verify: `pytest -v`, file inspection, `git diff --stat`.

## Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| FreeCAD not installed / import unavailable | High | Isolated conda env; environment check; integration tests skip explicitly; document exact install route. |
| Loft self-intersects at root due to twist | High | Root embed + 50% chord axis; test loft; if needed, add intermediate interpolated sections or use ruled loft with diagnostics. |
| Tip chord sweep makes actual envelope clearance smaller than nominal | Medium | Measure actual rotor envelope and duct radius; report nominal 1.0 mm and actual ~0.814 mm; verify rotor still fits and document the distinction. Do not silently change B0. |
| Blade root touches hub only at a tangent plane | High | 1.5 mm embedded root section; validate one fused solid and volume continuity. |
| STEP/STL export API differences across FreeCAD versions | Medium | Verify files after export; use both `Import.export` and `MeshPart.meshFromShape`; document version. |
| Headless preview unavailable | Medium | Render FreeCAD tessellation with matplotlib Agg; no GUI dependency. |
| Generated artifacts accidentally overwrite B0 | Medium | Refuse non-empty output; archive on explicit `--force`. |
| Python 3.14 base incompatibility | Low | CAD env uses Python 3.11; pure code targets 3.11+. |
| Existing notebook environment disturbed | Medium | No installs/upgrades in base; new env only; no edits to notebook. |

## Resolved decisions

- FreeCAD route: isolated conda environment (`fan-cad`, FreeCAD 1.1.3).
- Root embed (1.5 mm) and 50%-chord pitch axis adopted for B0; re-check at M3.
- Environment approved: `fan-cad`, FreeCAD 1.1.3, Python 3.11.18.
