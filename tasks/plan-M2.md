# Implementation Plan: Deterministic Experiment Engine (Milestone 2)

Source spec: `spec/SPEC-cad-autoresearch-M2.md` (approved 2026-12-12)
Project plan: `tasks/PROJECT_PLAN.md`
Archived M1 plan: `tasks/plan-M1.md`
Status: ready for human review

## Overview

Build M2 as five vertical slices: `design-space` → `experiment-store` →
`evaluator-contract` → `campaign-runner` → `dashboard-prototype`. Every slice
leaves the package runnable and testable. No LLM, CFD, acoustics, database, or
production dashboard. `cad_autoresearch` remains the main/root project; the
earlier classifier is preserved and never used to score geometry.

## Architecture decisions

- **Authoritative vs derived:** the seven design-space parameters are
  authoritative; `designation` is a label and `blade.stations` is recomputed by
  interpolation. Geometry is built from explicit continuous airfoil values.
- **B0 is frozen:** `configs/baseline_b0.json`, its artifact paths, its 45/45
  checks, and its geometry hash (`sha256:4b784399…`) must not change.
- **Evaluator independence:** the campaign runner calls an `Evaluator` protocol;
  `GeometryEvaluator` adapts the existing validation report. M3/M4 can add
  evaluators without changing the runner.
- **File-based store:** JSON records plus `index.json`, atomic writes,
  deterministic IDs, resume by skipping completed/failed experiments, archive
  on `--force`. Never delete a failure.
- **Valid/invalid only:** no proxy score, no "best" candidate in M2.
- **Headless first:** runner and store are a Python API; the FastAPI prototype
  is a thin client of that API. No DB, auth, or deployment.
- **Dependencies:** FastAPI + uvicorn (approved), httpx for tests; installed in
  the isolated `fan-cad` env only, never in the notebook environment.

## Dependency graph

```
design-space (Tasks 1–3)
       │
       ├──► experiment-store (Tasks 4–5) ──┐
       │                                    │
       └──► evaluator-contract (Task 6) ──┤
                                          ▼
                              campaign-runner (Tasks 7–9)
                                          │
                                          ▼
                              dashboard-prototype (Tasks 10–11)
                                          │
                                          ▼
                              verify + G2 review (Task 12)
```

`generate_baseline()` stays stable; `generate_design()` (Task 8) is the new
generalized entry point used by the runner.

## Task list

### Phase 1: Design space and mutation

**Task 1: Design-space schema and loader** (S, no dependencies)

- Description: add `configs/design_space_b0.json` and `engine/design_space.py`
  with loader/validation. Bounds only; baseline values read from B0.
- Acceptance:
  - Exactly seven parameters with bounds matching `PROJECT_MASTER.md` §3.
  - Baseline values are read from `baseline_b0.json`, not duplicated; invalid
    schema/bounds raise `DesignSpaceError` with field paths.
  - Pure tests cover valid and invalid design-space files.
- Verification: `python3 -m pytest cad_autoresearch/tests/test_design_space.py -v`
- Files: `configs/design_space_b0.json`, `engine/design_space.py`,
  `tests/test_design_space.py`.

**Task 2: Airfoil generation from explicit parameters** (M, no dependencies)

- Description: add an airfoil builder taking `max_camber`, `camber_position`,
  `max_thickness`; make `blade.py` pass the explicit config values instead of
  `designation`.
- Acceptance:
  - B0 airfoil geometry is unchanged; B0 geometry hash remains
    `sha256:4b784399…`.
  - Continuous non-integer parameters produce correct camber/thickness.
  - `designation` no longer affects geometry.
- Verification: `python3 -m pytest cad_autoresearch/tests/test_airfoil.py
  cad_autoresearch/tests/test_geometry.py -v` plus dry-run hash check.
- Files: `cad/airfoil.py`, `cad/blade.py`, `tests/test_airfoil.py`,
  `tests/test_geometry.py`.

**Task 3: Config label semantics and mutation API** (M, depends on 1–2)

- Description: `parse_config()` accepts derived labels (B0 keeps `"4412"`);
  implement `mutate(point, path, value)` and `build_config(point)` with
  deterministic derived-field recomputation.
- Acceptance:
  - B0 config parses unchanged and hash is stable; old designation-mismatch
    test is replaced by label-semantics tests.
  - Mutating one parameter changes only that field plus derived stations/label.
  - Invalid generated configs raise `ConfigError` before CAD.
- Verification: `python3 -m pytest cad_autoresearch/tests/test_parameters.py
  cad_autoresearch/tests/test_design_space.py -v`
- Files: `config.py`, `engine/design_space.py`, `tests/test_parameters.py`.

### Checkpoint A: Pure foundation

- [ ] Pure tests pass without FreeCAD.
- [ ] `generate_baseline.py --dry-run` succeeds with B0 values.
- [ ] B0 hash unchanged; no test edits hide a regression.

### Phase 2: Experiment store and evaluator

**Task 4: Store schema and atomic records** (S, no dependencies)

- Description: `engine/store.py` with experiment record schema version 2.0,
  atomic writes, and `index.json`.
- Acceptance:
  - All spec fields recorded; B0 record untouched; writes are atomic.
  - Tests verify record round-trip and cleanup of temp files on failure.
- Verification: `python3 -m pytest cad_autoresearch/tests/test_store.py -v`
- Files: `engine/store.py`, `tests/test_store.py`.

**Task 5: Query, resume, and idempotency** (S, depends on 4)

- Description: `query(status=...)`, `resume(campaign_id)`, deterministic IDs,
  and UTC-stamped archive on `--force`.
- Acceptance:
  - Rerun skips completed/failed experiments; no duplicate records.
  - `resume` produces identical decisions and hashes; `--force` archives, never
    deletes.
- Verification: `python3 -m pytest cad_autoresearch/tests/test_store.py -v`
- Files: `engine/store.py`, `tests/test_store.py`.

**Task 6: Evaluator protocol and geometry adapter** (S, no dependencies)

- Description: `engine/evaluator.py` with `Evaluator`, `EvaluationResult`, and
  `GeometryEvaluator` adapting `validation.json`.
- Acceptance:
  - Fake evaluator and `GeometryEvaluator` both satisfy the protocol.
  - Status, measurements, limitations, provenance, and failure reason map
    correctly from the validation report.
- Verification: `python3 -m pytest cad_autoresearch/tests/test_evaluator.py -v`
- Files: `engine/evaluator.py`, `tests/test_evaluator.py`.

### Checkpoint B: Store + evaluator

- [ ] Record/index/resume tests pass headlessly.
- [ ] Contract tests pass with a fake evaluator; M3 can implement it later.

### Phase 3: Campaign runner

**Task 7: OFAT enumeration and dry-run CLI** (M, depends on 1 and 3)

- Description: `engine/campaign.py` enumerator and `scripts/run_campaign.py
  --dry-run`.
- Acceptance:
  - Exactly 15 candidates; sorted parameter IDs; low before high; generated
    hypothesis text is deterministic.
  - Dry run emits configs, hashes, and config-level validity with no FreeCAD.
- Verification: `python3 cad_autoresearch/scripts/run_campaign.py --dry-run`
  and `python3 -m pytest cad_autoresearch/tests/test_campaign.py -v`
- Files: `engine/campaign.py`, `scripts/run_campaign.py`,
  `tests/test_campaign.py`.

**Task 8: `generate_design()` without changing B0** (M, depends on 3)

- Description: add `generate_design(config, output_dir, experiments_dir, ...)`;
  keep `generate_baseline()` as a thin B0 wrapper.
- Acceptance:
  - B0 artifacts keep their paths; 45/45 checks; hash unchanged.
  - `generate_design` emits the same artifact set into caller-provided dirs.
- Verification: full FreeCAD integration test for B0 and
  `validate_baseline.py --report cad_autoresearch/exports/B0/validation.json`.
- Files: `cad/generator.py`, `tests/test_integration_freecad.py`.

**Task 9: Campaign execution, failures, and report** (M, depends on 5, 6, 7, 8)

- Description: runner calls `generate_design` + evaluator, records all failure
  classes, and writes the campaign report.
- Acceptance:
  - Full 15-experiment campaign completes; invalid candidates preserved; only
    valid/invalid decisions.
  - Interrupted campaign resumes; rerun is idempotent; report explicitly says
    no aerodynamic or acoustic ranking was performed.
- Verification: 3-candidate FreeCAD integration test plus one full campaign run
  as a verification artifact.
- Files: `engine/campaign.py`, `scripts/run_campaign.py`,
  `tests/test_campaign.py`.

### Checkpoint D: Headless campaign

- [ ] A complete 15-experiment campaign runs and reports honestly.
- [ ] Invalid geometry is never promoted; failures remain in the store.
- [ ] B0 regression still 45/45.

### Phase 4: Dashboard prototype

**Task 10: FastAPI bridge to runner/store** (M, depends on 5 and 9)

- Description: `dashboard/server.py` FastAPI app with read endpoints and a run
  endpoint that calls the runner API; `scripts/serve_dashboard.py` launcher.
- Acceptance:
  - Endpoints list campaigns/experiments and expose artifact paths.
  - Run endpoint starts a campaign in a background task; no DB/auth/deployment.
  - FastAPI TestClient tests pass (httpx in the CAD env).
- Verification: `python3 -m pytest cad_autoresearch/tests/test_dashboard.py -v`
- Files: `dashboard/__init__.py`, `dashboard/server.py`,
  `scripts/serve_dashboard.py`, `tests/test_dashboard.py`.

**Task 11: Minimal UI** (S, depends on 10)

- Description: static HTML/JS showing campaign progress, decisions/failures,
  artifact links (preview PNG, validation.json, experiment.json), and a run
  button.
- Acceptance:
  - UI lists experiments and follows artifact links; run button triggers the
    API and status updates.
  - Static file and TestClient smoke tests pass.
- Verification: `python3 -m pytest cad_autoresearch/tests/test_dashboard.py -v`
  and a manual local check at `http://localhost:8765`.
- Files: `dashboard/static/index.html`, `dashboard/static/app.js`,
  `tests/test_dashboard.py`.

### Checkpoint E: Dashboard prototype

- [ ] Prototype launches a campaign and displays artifacts and process state.
- [ ] No production-dashboard features (DB, auth, deployment) were added.

### Phase 5: Verify and gate

**Task 12: Full verification and gate evidence** (S, depends on all)

- Description: run the full suite, the campaign report, B0 regression, and
  update docs with M2 status.
- Acceptance:
  - Full FreeCAD suite passes; pure suite skips honestly.
  - B0 45/45 and hash stable; campaign report complete; dashboard smoke passed.
  - Spec, README, project master, and project plan reflect M2 completion.
- Verification: full `pytest`, `validate_baseline.py`, `--dry-run`, and report
  inspection.
- Files: documentation and generated report only.

## Gate G2 evidence

- [ ] 15-experiment campaign report with preserved failures.
- [ ] Determinism: rerun produces identical decisions and hashes.
- [ ] Resume from interruption works.
- [ ] Dashboard prototype demonstrated.
- [ ] No LLM/CFD/acoustics/database/production-dashboard code.
- [ ] Human review before M3.

## Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| B0 hash changes during refactor | High | Golden hash test in Tasks 2/3/8; revert any config serialization change. |
| Derived stations drift | High | Single `build_config()` path; config validation before CAD. |
| Store schema churn | Medium | Freeze schema 2.0; additive changes only. |
| Dashboard scope grows | Medium | Prototype-only boundary; production dashboard stays M7; no DB/auth/deploy. |
| FastAPI/httpx unavailable | Medium | Install only in `fan-cad` env with approval already granted; tests skip clearly if missing. |
| Full campaign disk use | Low | ~200 MB git-ignored; `--force` archives rather than deletes. |

## Parallelization opportunities

- Tasks 1–3, 4–5, and 6 can run in parallel once the spec is stable.
- Tasks 7–9 are sequential (runner depends on store + evaluator + generation).
- Tasks 10–11 are sequential and depend on the runner API.

## Open questions

None blocking. Deferred decisions are in `tasks/PROJECT_PLAN.md` §10 and the M2
spec's open questions (notebook location remains unchanged; label format and
artifact retention use the recommended defaults).

## Definition of done

Every task above has acceptance criteria and a verification command, is ordered
by dependency, touches at most five files, and has a checkpoint after each
phase. Implementation starts only after this plan is approved.
