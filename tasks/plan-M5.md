# Implementation Plan: Intelligent Research Agent (Milestone 5)

Source spec: `spec/SPEC-cad-autoresearch-M5.md` (approved 2026-12-12)
Archived plans: `plan-M1.md` … `plan-M4.md`
Status: ready for implementation

## Overview

Build an OpenCode-API-backed research agent that proposes bounded parameter
changes from experiment history. Pure schema/context/guardrail/replay logic comes
first; the API client is isolated and never called by tests. M5 adds no
autonomous loop.

## Architecture decisions

- OpenCode API client reads endpoint/key/model from env; no secrets committed.
- Proposal is a frozen dataclass + JSON schema; guardrails enforced before use.
- History context comes from M2 store records only; no CAD binaries.
- Replay records prompt/model/settings/response/hash; non-determinism recorded.
- Fake responder used for all tests; real API call is a manual smoke check.

## Dependency graph

```
schema + config (Task 1)
       │
       ▼
context builder (Task 2) ──► proposer + guardrails (Task 3)
                                   │
                                   ▼
                     Checkpoint A → replay (Task 4)
                                   │
                                   ▼
                     OpenCode client + CLI (Tasks 5–6)
                                   │
                                   ▼
                     verify, docs, push (Task 7)
```

## Task list

**Task 1: Proposal schema and config** (S)
- Acceptance: valid proposal accepted; out-of-bounds/unknown/evidence/decision fields rejected.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_agent_schema -v`
- Files: `agent/schema.py`, `configs/agent_b0.json`, tests.

**Task 2: History context builder** (S, depends on 1)
- Acceptance: deterministic records; parameters/metrics/decisions/failures; no binaries.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_agent_context -v`
- Files: `agent/context.py`, tests.

**Task 3: Proposer with fake responder** (M, depends on 2)
- Acceptance: satisfies proposer interface; guardrails; rejected proposals preserved.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_agent_proposer -v`
- Files: `agent/proposer.py`, tests.

### Checkpoint A
- Pure tests pass; no network calls.

**Task 4: Replay record/restore** (S, depends on 3)
- Acceptance: replay equality or explicit non-determinism record.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_agent_replay -v`
- Files: `agent/replay.py`, tests.

**Task 5: OpenCode API client** (S, depends on 3)
- Acceptance: env-configured client; no secrets in repo; manual smoke only.
- Verify: import/config test; no test calls the API.
- Files: `agent/opencode_client.py`, tests.

**Task 6: `propose.py` CLI** (S, depends on 4, 5)
- Acceptance: `--dry-run` deterministic; `--replay` works; real mode requires approval.
- Verify: CLI smoke tests.
- Files: `scripts/propose.py`, tests.

**Task 7: Verify, docs, push** (S)
- Acceptance: full suite green; docs updated; push.
- Verify: pytest, git status.

## Checkpoints
- A after Task 3.
- G5 after Task 7 + human review.

## Risks
| Risk | Mitigation |
|---|---|
| API cost | fake responder in tests; token cap; explicit approval for real calls. |
| Non-deterministic model | record mismatch; temperature 0; pin model id. |
| Hallucinated evidence | validate all evidence IDs against store. |
| Out-of-bounds proposals | guardrails before acceptance. |
| Secrets in repo | env-only config; scan before commit. |
