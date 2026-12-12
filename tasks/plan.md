# Implementation Plan: Full-Fan CFD Evaluation (Milestone 4)

Source spec: `spec/SPEC-cad-autoresearch-M4.md` (approved 2026-12-12)
Archived plans: `plan-M1.md`, `plan-M2.md`, `plan-M3.md`
Status: ready for implementation

## Overview

Build an OpenFOAM-backed full-fan evaluator using the M2 evaluator contract.
Pure case generation and adapter logic come first, then the isolated conda
environment, then runner integration and validation. Steady MRF first; no
acoustics, ranking, LLM, or production dashboard.

## Architecture decisions

- `fan-cfd` env: conda-forge `openfoam=2412`, Python 3.11; isolated.
- Case pipeline: `blockMesh` → `snappyHexMesh` → `simpleFoam` with MRF.
- Air: ρ=1.2 kg/m³, ν=1.5e-5 m²/s, incompressible/steady.
- Fan curve sampled by inlet velocity; Δp and torque from solver outputs.
- `OpenFoamEvaluator` returns `EvaluationResult`; M2 schema unchanged.
- Failures preserved with logs; no fabricated values.

## Dependency graph

```
conditions + case writer (Tasks 1–2)
        │
        ▼
adapter with fake runner (Task 3)
        │
        ▼
fan-cfd env + real smoke (Task 4)
        │
        ▼
runner flag (Task 5) → validation (Task 6) → verify + push (Task 7)
```

## Task list

**Task 1: CFD conditions and config** (S)
- Acceptance: operating points and air properties from config; deterministic.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_cfd_conditions -v`
- Files: `cfd/conditions.py`, `configs/cfd_b0.json`, tests.

**Task 2: Case writer** (M, depends on 1)
- Acceptance: complete OpenFOAM case tree with hashes; no solver invoked.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_cfd_case -v`
- Files: `cfd/case.py`, `scripts/run_cfd.py`, tests.

**Task 3: Adapter with fake runner** (M, depends on 2)
- Acceptance: protocol satisfied; parsed metrics/provenance/failures.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_cfd_adapter -v`
- Files: `cfd/openfoam_adapter.py`, tests.

### Checkpoint A
- Pure tests pass; `run_cfd.py --dry-run` deterministic.

**Task 4: fan-cfd env and real smoke test** (M, depends on 3)
- Acceptance: OpenFOAM available; one real case runs and skips cleanly if absent.
- Verify: `conda run -n fan-cfd python -m unittest ...test_integration_openfoam -v`
- Files: integration test, docs.

**Task 5: Runner `--evaluator openfoam-cfd`** (S, depends on 3, 4)
- Acceptance: selects adapter; M2 schema unchanged.
- Verify: focused campaign test.
- Files: `scripts/run_campaign.py`, `engine/campaign.py`, tests.

**Task 6: Validation cases** (M, depends on 4, 5)
- Acceptance: mesh independence, convergence, fan-law check or explicit limitation.
- Verify: validation report + tests.
- Files: `cfd/validation.py`, tests.

**Task 7: Verify, gate G4, push** (S, depends on all)
- Acceptance: full suite green; docs updated; push to origin.
- Verify: full pytest, CLI dry runs, git status.

## Checkpoints
- A after Task 3.
- G4 after Task 7 and human review.

## Risks
| Risk | Mitigation |
|---|---|
| OpenFOAM conda build issues | Isolated env; source/container fallback documented. |
| Meshing failure from STL | Validate surfaces first; preserve logs; no fabricated metrics. |
| Solver cost | Cap per point; small test case only. |
| Pitch/airflow convention | 2D/CFD limitation recorded; no fan-level overclaim. |
