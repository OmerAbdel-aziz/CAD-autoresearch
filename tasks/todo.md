# Milestone 6 Task List

Status: ready for implementation. Source: `tasks/plan.md`,
`spec/SPEC-cad-autoresearch-M6.md` (approved).

## Phase 1 — Pure campaign logic

- [x] Task 1: Budget accounting and config (`campaign/budgets.py`, `configs/campaign_b0.json`)
- [x] Task 2: Best-candidate registry (`campaign/registry.py`)
- [x] Task 3: Autonomous runner with fakes (`campaign/runner.py`)

### Checkpoint A
- [x] Pure tests pass; no API/solver calls

## Phase 2 — CLI and verification

- [x] Task 4: `run_autonomous.py` CLI
- [x] Task 5: Full verification, docs, push

### Gate G6
- [x] Full suite passes; M1–M5 regressions green
- [x] No real API/solver call in tests; no secrets committed
- [ ] Pushed to origin
- [ ] Human review before M7
