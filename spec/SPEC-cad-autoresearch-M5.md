# Spec: Intelligent Research Agent — Milestone 5 (V1)

Status: implemented — M5 closed 2026-12-12
Date: 2026-12-12
Sources: `PROJECT_MASTER.md`, `tasks/PROJECT_PLAN.md`, M2/M3/M4 specs
Code baseline: `cad_autoresearch` at `ca92160`

## 1. Objective

Add an **LLM research agent** that proposes bounded parameter changes from the
experiment history, with evidence-backed rationale, replay, and guardrails. The
agent is a replaceable component; evaluators remain authoritative. Success is a
schema-valid, in-bounds, auditable proposal that can be replayed without running
the loop autonomously (that is M6).

The model gateway is the **OpenCode API** (user decision). No API keys or
endpoints are stored in the repository.

## 2. Assumptions I'm making

Correct these now or approve them with the spec:

1. OpenCode API is reachable through environment configuration; endpoint,
   credentials, and exact model id are read from env vars, never committed.
   Proposed names: `OPENCODE_API_BASE_URL`, `OPENCODE_API_KEY`, `OPENCODE_MODEL`.
2. The model id is pinned in `configs/agent_b0.json` and recorded in every
   proposal/replay record; changing it requires config + approval.
3. Proposals are constrained to the M2 design-space bounds; no new parameters.
4. Context is built from experiment records only: parameters, decisions,
   metrics, failure reasons, and lineage. No raw CAD binary is sent.
5. A proposal is a `parameter_changes` map plus hypothesis, expected effect,
   and evidence references to existing experiment IDs.
6. Replay records the exact prompt, model/settings, response, and response hash;
   a replay with identical history and settings must produce the same proposal.
   If the provider is non-deterministic, the mismatch is recorded, not hidden.
7. The agent never marks a candidate valid/invalid and never promotes one.
8. M5 adds no autonomous campaign loop, no dashboard changes, and no new
   evaluators.
9. Real API calls cost money: `--dry-run` uses a fake responder; real calls
   require explicit approval and a per-campaign token cap.

## 3. Commands

```bash
# Pure proposal generation with a fake responder (no API call):
PYTHONPATH=. python3 cad_autoresearch/scripts/propose.py --campaign C1 --dry-run

# Replay a recorded proposal without calling the model:
python3 cad_autoresearch/scripts/propose.py --replay \
  cad_autoresearch/experiments/agent/C1-001.json

# Real proposal (requires env configuration and approval):
python3 cad_autoresearch/scripts/propose.py --campaign C1
```

Tests:

```bash
PYTHONPATH=. python3 -m unittest discover -s cad_autoresearch/tests -p 'test_*.py'
```

`--dry-run` must never make a network call and must emit deterministic proposals.

## 4. Project structure

```
cad_autoresearch/
  agent/
    __init__.py
    schema.py            # Proposal dataclass + JSON schema validation
    context.py           # build history context from experiment store
    opencode_client.py   # OpenCode API client (env-configured)
    proposer.py          # guardrails, prompt construction, proposal creation
    replay.py            # record/replay prompts, settings, responses
  configs/agent_b0.json
  scripts/propose.py
  experiments/agent/     # generated proposal records (git-ignored)
  tests/
    test_agent_schema.py
    test_agent_context.py
    test_agent_proposer.py
    test_agent_replay.py
```

## 5. Proposal contract

```python
@dataclass(frozen=True)
class Proposal:
    campaign_id: str
    parent_experiment: str
    parameter_changes: dict[str, dict[str, float]]
    hypothesis: str
    expected_effect: str
    evidence: tuple[str, ...]
    model: str
    prompt_sha256: str
    response_sha256: str
```

Guardrails enforced before a proposal is accepted:

- every key in `parameter_changes` exists in the design space;
- every value lies within its declared bounds;
- at least one parameter changes and only bounded parameters change;
- every evidence ID exists in the store;
- no decision/validity field is accepted from the model;
- raw model text that fails schema validation is rejected and preserved as a
  failure, not silently repaired.

`Proposer.propose(history, design_space) -> Proposal` is the interface M6 will
call. The runner remains responsible for turning a proposal into a candidate via
M2's `mutate`/`build_config`.

## 6. Code style

Snake_case, frozen dataclasses for values, stdlib-only pure modules, external API
calls in one client module, atomic JSON via `write_json_atomic`, no hardcoded B0
values outside config.

Example shape:

```python
history = load_history(root, campaign_id="C1")
proposal = proposer.propose(history, design_space)
assert set(proposal.parameter_changes) <= set(design_space_parameters)
```

## 7. Testing strategy

- **Schema tests:** accept valid proposals, reject out-of-bounds, unknown
  parameters, missing evidence, and model-supplied decisions.
- **Context tests:** history context contains parameters, metrics, decisions,
  failures; excludes CAD binaries; deterministic ordering.
- **Proposer tests:** fake responder; guardrail rejection preserved as failure;
  prompt includes evidence IDs and design-space bounds.
- **Replay tests:** record/replay equality; provider non-determinism recorded.
- No real API call in the test suite; integration with OpenCode API is a manual
  smoke check after approval.

## 8. Boundaries

**Always:** validate proposals before use; record prompts/settings/responses;
preserve rejected proposals; run tests after each slice; report actual model
status.

**Ask first:** real API calls, changing model/provider, raising the token cap,
adding dependencies, pushing to remote.

**Never:** edit the notebook; let the model grade geometry; fabricate evidence;
promote a candidate; exceed the approved token cap; add autonomous execution,
CFD/acoustic changes, dashboard changes, or classifier evaluation.

## 9. Success criteria

1. OpenCode API client reads endpoint/credentials from env; nothing committed.
2. `--dry-run` emits deterministic, schema-valid proposals without network.
3. Guardrails reject out-of-bounds, unknown parameters, missing evidence, and
   model-supplied decisions; rejections preserved.
4. Proposals reference real experiment IDs and design-space bounds.
5. Replay reproduces a proposal or explicitly records non-determinism.
6. Agent never returns validity/promotion fields.
7. Pure tests pass; no real API call occurred during tests.
8. No autonomous loop, evaluator change, dashboard change, or classifier use.

## Implementation outcome (2026-12-12)

M5 is implemented and verified. All tests used a fake responder; **no real API
call was made and no credential was committed**.

| Result | Evidence |
|---|---|
| Full suite | 193 passed, 1 skipped, 8 subtests (438.8 s) |
| Guardrails | out-of-bounds, unknown params, missing evidence, model decision fields rejected |
| Context | deterministic history from store records; no artifact binaries in prompts |
| Replay | record/restore with match and explicit mismatch detection |
| Client | env-only OpenCode config; mocked transport test; no secrets in repo |
| CLI | `--dry-run` and `--replay` smoke tests pass without network |

The OpenCode endpoint/model id, token cap, and temperature defaults remain open
questions; no real call was attempted before they are confirmed.

## 10. Out of scope (deferred)

- Autonomous campaign loop and stopping rules (M6).
- Production dashboard display of agent reasoning (M7).
- Acoustic evaluation (M4A).
- New evaluators, structural/manufacturing review, or final approval (M7).
- Fine-tuning or training a new model.

## 11. Open questions

1. Confirm the env var names and exact OpenCode endpoint/model id.
2. Confirm the per-campaign token cap (recommended 100k tokens).
3. Confirm whether temperature is fixed at 0 for replay determinism (recommended yes).
