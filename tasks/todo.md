# Milestone 2 Task List

Status: ready for human review. Source: `tasks/plan.md`,
`spec/SPEC-fan-autoresearch-M2.md` (approved).

## Phase 1 — Design space and mutation

- [x] Task 1: Design-space schema and loader (`configs/design_space_b0.json`, `engine/design_space.py`)
- [x] Task 2: Airfoil generation from explicit parameters (`cad/airfoil.py`, `cad/blade.py`)
- [x] Task 3: Config label semantics and mutation API (`config.py`, `engine/design_space.py`)

### Checkpoint A — Pure foundation
- [x] Pure tests pass without FreeCAD
- [x] `generate_baseline.py --dry-run` succeeds
- [x] B0 hash unchanged (`sha256:4b784399…`)

## Phase 2 — Store and evaluator

- [x] Task 4: Store schema and atomic records (`engine/store.py`)
- [x] Task 5: Query, resume, and idempotency (`engine/store.py`)
- [x] Task 6: Evaluator protocol and geometry adapter (`engine/evaluator.py`)

### Checkpoint B — Store + evaluator
- [x] Record/index/resume tests pass headlessly
- [x] Fake evaluator satisfies the contract

## Phase 3 — Campaign runner

- [x] Task 7: OFAT enumeration and dry-run CLI (`engine/campaign.py`, `scripts/run_campaign.py`)
- [x] Task 8: `generate_design()` without changing B0 (`cad/generator.py`)
- [ ] Task 9: Campaign execution, failures, and report (`engine/campaign.py`, `scripts/run_campaign.py`)

### Checkpoint D — Headless campaign
- [ ] 15-experiment campaign completes with failures preserved
- [ ] Rerun is idempotent; resume works
- [ ] B0 regression 45/45

## Phase 4 — Dashboard prototype

- [ ] Task 10: FastAPI bridge to runner/store (`dashboard/server.py`, `scripts/serve_dashboard.py`)
- [ ] Task 11: Minimal UI (`dashboard/static/index.html`, `dashboard/static/app.js`)

### Checkpoint E — Dashboard prototype
- [ ] Prototype launches a campaign and displays artifacts/process
- [ ] No DB/auth/deployment/production-dashboard features

## Phase 5 — Verify and gate

- [ ] Task 12: Full verification and gate evidence (docs + report)

### Gate G2
- [ ] Full FreeCAD suite passes; pure suite skips honestly
- [ ] Campaign report complete; determinism verified
- [ ] No LLM/CFD/acoustics/database/production-dashboard code
- [ ] Human review before M3
