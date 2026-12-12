# Milestone 4 Task List

Status: ready for implementation. Source: `tasks/plan.md`,
`spec/SPEC-cad-autoresearch-M4.md` (approved).

## Phase 1 — Pure CFD foundation

- [x] Task 1: CFD conditions and config (`cfd/conditions.py`, `configs/cfd_b0.json`)
- [x] Task 2: Case writer (`cfd/case.py`, `scripts/run_cfd.py`)
- [x] Task 3: Adapter with fake runner (`cfd/openfoam_adapter.py`)

### Checkpoint A
- [x] Pure tests pass without OpenFOAM
- [x] `run_cfd.py --dry-run` deterministic

## Phase 2 — Real solver and integration

- [ ] Task 4: fan-cfd env and real smoke test
- [ ] Task 5: Runner `--evaluator openfoam-cfd`

### Checkpoint B
- [ ] Real OpenFOAM case runs or skips honestly
- [ ] M2 record schema unchanged

## Phase 3 — Validation and gate

- [ ] Task 6: Validation cases (`cfd/validation.py`)
- [ ] Task 7: Full verification, docs, push

### Gate G4
- [ ] Full suite passes; B0/M2/M3 regressions green
- [ ] Limitations and no-overclaim verified
- [ ] Pushed to origin
- [ ] Human review before M5
