# Milestone 6 Task List

Status: ready for implementation. Source: `tasks/plan.md`,
`spec/SPEC-cad-autoresearch-M6.md` (approved).

## Phase 1 — Pure campaign logic

- [ ] Task 1: Budget accounting and config (`campaign/budgets.py`, `configs/campaign_b0.json`)
- [ ] Task 2: Best-candidate registry (`campaign/registry.py`)
- [ ] Task 3: Autonomous runner with fakes (`campaign/runner.py`)

### Checkpoint A
- [ ] Pure tests pass; no API/solver calls

## Phase 2 — CLI and verification

- [ ] Task 4: `run_autonomous.py` CLI
- [ ] Task 5: Full verification, docs, push

### Gate G6
- [ ] Full suite passes; M1–M5 regressions green
- [ ] No real API/solver call in tests; no secrets committed
- [ ] Pushed to origin
- [ ] Human review before M7
