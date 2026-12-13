# Implementation Plan: Final Engineering Review (Milestone 7)

Source spec: `spec/SPEC-cad-autoresearch-M7.md` (approved 2026-12-13)
Archived plans: `plan-M1.md` … `plan-M6.md`
Status: ready for implementation

## Overview

Build the final review: baseline-vs-optimized report, FDM printability screening,
human approval gate, production dashboard, and final CAD export. Pure logic first;
no new evaluators, no classifier, no auto-promotion.

## Architecture decisions

- FDM screening is geometric only; no FEA or strength claims.
- Best candidate comes from M6 registry; final CAD exported only after approval.
- Production dashboard reuses FastAPI pattern and serves real artifacts.
- Approval record includes reviewer, rationale, hash, and timestamp.

## Dependency graph

```
compare (Task 1) ─┐
fdm (Task 2) ─────┼─► approval (Task 3) ─► dashboard (Task 4) ─► verify/push (Task 5)
config (Task 1)  ─┘
```

## Task list

**Task 1: Baseline-vs-optimized comparison** (S)
- Acceptance: deterministic report; real records; missing data explicit; no geometry-only ranking.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_review_compare -v`
- Files: `review/compare.py`, `configs/review_b0.json`, tests.

**Task 2: FDM printability screening** (S)
- Acceptance: nozzle/layer/thin-tip checks; warnings/failures with measured values; no geometry edits.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_review_fdm -v`
- Files: `review/fdm.py`, tests.

**Task 3: Human approval gate** (S, depends on 1)
- Acceptance: valid candidate only; reviewer/rationale required; hash recorded; conflicts rejected.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_review_approval -v`
- Files: `review/approval.py`, tests.

### Checkpoint A
- Pure tests pass; no CAD export or approval written.

**Task 4: Production dashboard and CLI** (M, depends on 1–3)
- Acceptance: artifact endpoints, timeline, comparison link, approval status; dry-run CLI.
- Verify: dashboard tests + `finalize_review.py --dry-run`.
- Files: `review/final_dashboard.py`, scripts, tests.

**Task 5: Verify, docs, push** (S)
- Acceptance: full suite green; docs updated; push.

## Checkpoints
- A after Task 3.
- G7 after Task 5 + human approval (design acceptance remains human).

## Risks
| Risk | Mitigation |
|---|---|
| Overclaiming FDM strength | geometric-only checks; explicit limitations. |
| Auto-promotion | approval required; final exports only after approval. |
| Missing metrics | marked missing, never fabricated. |
| Thin tip section | reported as warning/failure, not edited. |
