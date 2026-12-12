# Implementation Plan: Autonomous Campaigns (Milestone 6)

Source spec: `spec/SPEC-cad-autoresearch-M6.md` (approved 2026-12-12)
Archived plans: `plan-M1.md` … `plan-M5.md`
Status: ready for implementation

## Overview

Build the autonomous campaign loop, budget accounting, and best-candidate
registry. All tests use a fake proposer and fake evaluator; no API or solver
calls. M6 adds no dashboard code and never promotes a design.

## Architecture decisions

- M5 `Proposer` and M2 `Evaluator` are injected interfaces.
- M2 store records every attempt; state persists spent budget and strikes.
- Stop on 10 candidates, 4 core-hours, or 3 consecutive strikes.
- Registry ranks only valid candidates on a recorded evaluator metric.
- `--dry-run` is the only executable path in tests.

## Dependency graph

```
budgets (Task 1) ──┐
registry (Task 2) ─┼─► runner (Task 3) ─► Checkpoint A
config (Task 1)   ─┘        │
                            ▼
                  CLI (Task 4) ─► verify/docs/push (Task 5)
```

## Task list

**Task 1: Budget accounting and config** (S)
- Acceptance: 10-run / 4 core-hour / 3-strike rules; deterministic state.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_campaign_budgets -v`
- Files: `campaign/budgets.py`, `configs/campaign_b0.json`, tests.

**Task 2: Best-candidate registry** (S)
- Acceptance: valid candidates only; documented metric; geometry-only limitation.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_campaign_registry -v`
- Files: `campaign/registry.py`, tests.

**Task 3: Autonomous runner with fakes** (M, depends on 1–2)
- Acceptance: full loop, failures preserved, strikes/budget stops, resume, no duplicates.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_campaign_runner -v`
- Files: `campaign/runner.py`, tests.

### Checkpoint A
- Pure tests pass; no API/solver calls.

**Task 4: `run_autonomous.py` CLI** (S, depends on 3)
- Acceptance: `--dry-run` deterministic; `--replay`/`--force` safe.
- Verify: CLI smoke tests.
- Files: `scripts/run_autonomous.py`, tests.

**Task 5: Verify, docs, push** (S)
- Acceptance: full suite green; docs updated; push.
- Verify: pytest, git status.

## Checkpoints
- A after Task 3.
- G6 after Task 5 + human review.

## Risks
| Risk | Mitigation |
|---|---|
| Runaway API/solver cost | fake in tests; hard caps; no real call before approval. |
| Silent retries | record every attempt; strikes persist. |
| False best candidate | valid-only registry; documented metric; no promotion. |
| Resume duplicates | M2 store semantics; state in campaign_state.json. |
