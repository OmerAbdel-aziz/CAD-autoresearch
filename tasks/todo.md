# Milestone 3 Task List

Status: ready for implementation. Source: `tasks/plan.md`,
`spec/SPEC-fan-autoresearch-M3.md` (approved).

## Phase 1 — Pure aero foundation

- [x] Task 1: Aero conditions module and config (`aero/conditions.py`, `configs/aero_b0.json`)
- [x] Task 2: Station coordinate writer (`aero/coordinates.py`, `scripts/run_aero.py`)

### Checkpoint A
- [x] Pure tests pass without XFOIL
- [x] `run_aero.py --dry-run` emits deterministic values

## Phase 2 — Evaluator and environment

- [x] Task 3: XFOIL adapter with fake runner (`aero/xfoil_adapter.py`)
- [ ] Task 4: Provision `fan-aero` and real XFOIL smoke test
- [ ] Task 5: Runner `--evaluator` flag (`scripts/run_campaign.py`, `engine/campaign.py`)

### Checkpoint B
- [ ] Aero evaluator runs on a real campaign candidate
- [ ] M2 store schema unchanged

## Phase 3 — Validation and gate

- [ ] Task 6: Validation cases and report (`aero/validation.py`)
- [ ] Task 7: Full verification, gate G3 evidence, documentation

### Gate G3
- [ ] Full suite passes; B0/M2 regressions green
- [ ] Limitations and no-fan-claim verified
- [ ] Push to origin after verification
- [ ] Human review before M4
