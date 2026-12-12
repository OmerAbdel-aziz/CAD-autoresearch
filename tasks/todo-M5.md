# Milestone 5 Task List

Status: ready for implementation. Source: `tasks/plan.md`,
`spec/SPEC-cad-autoresearch-M5.md` (approved).

## Phase 1 — Pure agent foundation

- [x] Task 1: Proposal schema and config (`agent/schema.py`, `configs/agent_b0.json`)
- [x] Task 2: History context builder (`agent/context.py`)
- [x] Task 3: Proposer with fake responder (`agent/proposer.py`)

### Checkpoint A
- [x] Pure tests pass; no network calls

## Phase 2 — Replay and API

- [x] Task 4: Replay record/restore (`agent/replay.py`)
- [x] Task 5: OpenCode API client (`agent/opencode_client.py`)
- [x] Task 6: `propose.py` CLI

### Checkpoint B
- [x] Replay works; CLI dry-run deterministic

## Phase 3 — Verification

- [x] Task 7: Full verification, docs, push

### Gate G5
- [x] Full suite passes; M1–M4 regressions green
- [x] No real API call in tests; no secrets committed
- [ ] Pushed to origin
- [ ] Human review before M6
