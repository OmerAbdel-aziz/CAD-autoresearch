# Implementation Plan: 2D Airfoil Evaluation (Milestone 3)

Source spec: `spec/SPEC-cad-autoresearch-M3.md` (approved 2026-12-12)
Archived plans: `tasks/plan-M1.md`, `tasks/plan-M2.md`
Status: ready for implementation

## Overview

Add a real XFOIL-backed 2D airfoil evaluator using the M2 `Evaluator` protocol.
Build the pure parts first (conditions, coordinates, adapter contract), then
provision the isolated XFOIL environment, then wire the evaluator into the
campaign runner and validate it. No CFD, acoustic, ranking, or fan-level claims.

## Architecture decisions

- `fan-aero` (Python 3.10 + conda-forge `libxfoil`) is separate from `fan-cad`
  and the notebook env. Source build is the fallback.
- XFOIL runs as a batch subprocess; decks, logs, and polars are written to the
  artifacts directory and hashed into provenance.
- Operating conditions are computed per station from RPM, radius, chord, and
  ν = 1.5e-5 m²/s; AoA is an independent −5°…+15° sweep, not derived from pitch.
- `XfoilEvaluator` returns `EvaluationResult`; the existing runner maps status
  to valid/invalid. No schema changes in M2.
- Unconverged runs are failures and are preserved with logs.

## Dependency graph

```
conditions + coordinates (Tasks 1–2)
        │
        ▼
xfoil adapter contract (Task 3)
        │
        ▼
fan-aero env + real XFOIL (Task 4)
        │
        ▼
runner integration (Task 5)
        │
        ▼
validation cases (Task 6)
        │
        ▼
verify + G3 (Task 7)
```

## Task list

**Task 1: Aero conditions module and config** (S, no dependencies)

- Acceptance: Re per station matches computed values (~2199 root, ~3456 tip for
  B0); AoA sweep is deterministic; invalid air properties raise clear errors.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_aero_conditions -v`
- Files: `aero/conditions.py`, `configs/aero_b0.json`, `tests/test_aero_conditions.py`.

**Task 2: Station coordinate writer** (S, depends on 1)

- Acceptance: five `.dat` files from config; profile geometry matches M1 golden
  NACA values; file hashes are deterministic; no FreeCAD needed.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_aero_coordinates -v`
- Files: `aero/coordinates.py`, `scripts/run_aero.py` (dry-run), tests.

**Task 3: XFOIL adapter with fake runner** (M, depends on 2)

- Acceptance: satisfies `Evaluator` protocol; fake polar text parses to CL/CD/CM;
  provenance, checks, limitations, and failure reasons populated; unconverged
  points fail rather than being dropped.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_xfoil_adapter -v`
- Files: `aero/xfoil_adapter.py`, `aero/__init__.py`, tests.

### Checkpoint A — Pure aero foundation
- Pure tests pass without XFOIL.
- `run_aero.py --dry-run` emits deterministic Re/AoA and coordinate hashes.

**Task 4: Provision `fan-aero` and real XFOIL smoke test** (M, depends on 3)

- Acceptance: XFOIL executable available in isolated env; version recorded;
  integration test runs one B0 station and skips clearly if unavailable.
- Verify: `conda run -n fan-aero python -m pytest cad_autoresearch/tests/test_integration_xfoil.py -q`
- Files: `tests/test_integration_xfoil.py`, docs for env bootstrap.

**Task 5: Runner `--evaluator` flag** (S, depends on 3, 4)

- Acceptance: `--evaluator xfoil-2d` selects the adapter; geometry evaluator
  remains the default; store schema unchanged; one M2 candidate evaluated.
- Verify: focused campaign test plus a real small campaign with aero evaluator.
- Files: `scripts/run_campaign.py`, `engine/campaign.py`, tests.

**Task 6: Validation cases and report** (M, depends on 4, 5)

- Acceptance: NACA 0012 symmetry check; coordinate golden check; convergence
  check; published reference used only if available, otherwise the limitation
  is recorded; no fabricated tolerance.
- Verify: validation report and tests; full suite.
- Files: `aero/validation.py`, `tests/test_aero_validation.py`, docs.

**Task 7: Full verification and gate evidence** (S, depends on all)

- Acceptance: full suite passes; B0 and M2 regressions green; docs updated;
  G3 evidence pack written; then push to origin as requested.
- Verify: full `pytest`, `validate_baseline.py`, dry runs, `git status`.
- Files: docs and reports only.

## Checkpoints

- **A:** pure foundation green.
- **B (after Task 5):** aero evaluator runs on a real candidate.
- **G3:** validation, limitations, and no-fan-claim verified before M4.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| `libxfoil` Python 3.10 build incompatible with fan-cad | Separate `fan-aero` env; do not touch fan-cad or notebook. |
| XFOIL fails at Re ~2k–5k | Record failures; do not substitute fabricated values; document low-Re limitation. |
| Published low-Re reference unavailable | Use symmetry/geometry/convergence checks and state the gap. |
| Pitch-to-inflow mapping implied from results | Explicit limitation in every result; no fan-level score. |
| Push fails due auth/network | Report clearly; do not claim pushed. |

## Open questions

See spec §12: `fan-aero` env approval (D12 resolved), reference-data fallback,
and AoA sweep range. None block Task 1.
