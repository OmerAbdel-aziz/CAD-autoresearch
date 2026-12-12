# Milestone 5 Task List

Status: ready for implementation. Source: `tasks/plan.md`,
`spec/SPEC-cad-autoresearch-M5.md` (approved).

## Phase 1 — Pure agent foundation

- [ ] Task 1: Proposal schema and config (`agent/schema.py`, `configs/agent_b0.json`)
- [ ] Task 2: History context builder (`agent/context.py`)
- [ ] Task 3: Proposer with fake responder (`agent/proposer.py`)

### Checkpoint A
- [ ] Pure tests pass; no network calls

## Phase 2 — Replay and API

- [ ] Task 4: Replay record/restore (`agent/replay.py`)
- [ ] Task 5: OpenCode API client (`agent/opencode_client.py`)
- [ ] Task 6: `propose.py` CLI

### Checkpoint B
- [ ] Replay works; CLI dry-run deterministic

## Phase 3 — Verification

- [ ] Task 7: Full verification, docs, push

### Gate G5
- [ ] Full suite passes; M1–M4 regressions green
- [ ] No real API call in tests; no secrets committed
- [ ] Pushed to origin
- [ ] Human review before M6
