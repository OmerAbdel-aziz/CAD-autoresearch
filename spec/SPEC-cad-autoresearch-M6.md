# Spec: Autonomous Optimization Campaigns — Milestone 6 (V1)

Status: implemented — M6 closed 2026-12-12
Date: 2026-12-12
Sources: `PROJECT_MASTER.md`, `tasks/PROJECT_PLAN.md`, M2–M5 specs
Code baseline: `cad_autoresearch` at `fed0e01`

## 1. Objective

Add the **autonomous campaign loop** that connects the M5 research agent to the
M2 experiment engine and the M3/M4 evaluators. Success is a budgeted, resumable
campaign that records every attempt, preserves failures, maintains a best-candidate
registry by a documented evaluator metric, and stops under explicit rules. Final
promotion stays human-controlled (M7).

Locked decision: **10 experiments, 4 core-hours per CFD point, stop after 3
consecutive invalid or non-improving proposals**.

## 2. Assumptions I'm making

Correct these now or approve them with the spec:

1. The M5 `Proposer` supplies bounded proposals from store history; the OpenCode
   API is env-configured and real calls require approval (as in M5).
2. The runner, not the agent, mutates configs via M2 `mutate`/`build_config` and
   selects the evaluator via `--evaluator`.
3. Metric for campaign ranking is evaluator-specific and recorded: `geometry-only`
   has no performance metric (no ranking), `xfoil-2d` uses station `cl_max`,
   `openfoam-cfd` uses efficiency/pressure from the fan curve.
4. "Non-improving" means no increase in the selected metric versus the current
   best valid candidate; with `geometry-only`, every valid candidate is equal.
5. Failures are never silently retried; a rejected proposal or failed evaluation
   is recorded and counted toward the 3-strike stop.
6. Core-hours are estimated per evaluator from recorded wall time; CFD uses the
   4 core-hour cap, geometry/XFOIL are effectively negligible.
7. Resume uses M2 store semantics: completed/failed records are skipped, no
   duplicate IDs, no archive except explicit `--force`.
8. The M2 dashboard prototype may display campaign state; M6 adds no UI code.
9. Best-candidate registry is a JSON file plus store record, never a promotion.

## 3. Commands

```bash
# Pure dry run: fake proposer + fake evaluator, no API/solver:
PYTHONPATH=. python3 cad_autoresearch/scripts/run_autonomous.py \
  --campaign A2 --dry-run

# Resume after interruption:
python3 cad_autoresearch/scripts/run_autonomous.py --campaign A2

# Archive and rerun:
python3 cad_autoresearch/scripts/run_autonomous.py --campaign A2 --force
```

Tests:

```bash
PYTHONPATH=. python3 -m unittest discover -s cad_autoresearch/tests -p 'test_*.py'
```

`--dry-run` must not call the OpenCode API or any solver.

## 4. Project structure

```
cad_autoresearch/
  campaign/
    __init__.py
    budgets.py          # budget accounting and stop rules (pure)
    registry.py         # best-candidate registry (pure)
    runner.py           # autonomous loop orchestration
  configs/campaign_b0.json
  scripts/run_autonomous.py
  experiments/autonomous/   # generated records (git-ignored)
  tests/
    test_campaign_budgets.py
    test_campaign_registry.py
    test_campaign_runner.py
```

## 5. Orchestration contract

```python
def run_autonomous(
    campaign_id: str,
    *,
    proposer: Proposer,
    evaluator: Evaluator,
    root: Path,
    max_experiments: int = 10,
    core_hour_cap: float = 4.0,
    strikes: int = 3,
    force: bool = False,
) -> dict[str, Any]:
    ...
```

Loop steps per experiment:

1. Build context from store; ask `proposer` for one bounded proposal.
2. Validate proposal guardrails; on rejection, record a `proposal_invalid` failure
   and increment strikes.
3. Mutate baseline design with M2 `build_config`; validate before CAD.
4. Generate CAD via M2 `generate_design`, evaluate via selected evaluator.
5. Record result with M2 `make_record` (schema v2), including evaluator
   provenance, metrics, decision, and failure reason.
6. Update budget accounting and best-candidate registry.
7. Stop if budget exhausted, strike limit reached, or all 10 experiments done.

The agent never marks validity; only evaluator `status` maps to valid/invalid.

## 6. Stop rules and budget accounting

- `max_experiments = 10` (including baseline? baseline B0 is the parent and is
  not re-run; the 10 are new candidates).
- `core_hour_cap = 4.0` per CFD point; geometry/XFOIL count 0.01 h per point.
- Stop when: 10 candidates attempted, total core-hours >= cap, or `strikes >= 3`.
- Strike increments on proposal rejection, config-invalid, CAD failure,
  evaluation failure, or a valid candidate that does not improve the metric.
- A valid improving candidate resets strikes to 0.
- Resume must preserve strike count and spent budget in `campaign_state.json`.

## 7. Best-candidate registry

```json
{
  "campaign_id": "A2",
  "metric": "openfoam-cfd.efficiency",
  "best": {
    "experiment_id": "A2-007",
    "geometry_hash": "sha256:...",
    "metric_value": 0.42,
    "decision": "valid"
  },
  "history": ["A2-001", "A2-003"]
}
```

- Only valid candidates are eligible.
- With `geometry-only`, registry records the first valid candidate and states
  that no performance ranking was possible.
- Registry is updated atomically and is never a promotion or approval.

## 8. Testing strategy

- **Budget tests:** cap and strike stops, resume state, no duplicate spend.
- **Registry tests:** best selection, no invalid entry, geometry-only limitation.
- **Runner tests:** fake proposer + fake evaluator; failures preserved; no API
  or solver called; idempotent rerun; force archives.
- Full suite must not call the OpenCode API or any solver.

## 9. Code style

Frozen dataclasses for values, stdlib-only pure modules, external calls behind
interfaces, atomic JSON via `write_json_atomic`, no secrets committed, no
hardcoded B0 values outside config.

## 10. Boundaries

**Always:** record every attempt; preserve failures and strike counts; validate
proposals and configs; resume safely; report actual evaluator status.

**Ask first:** real API calls, real solver runs, changing budgets/stop rules,
adding dependencies, pushing to remote.

**Never:** edit the notebook; let the agent grade; fabricate metrics; promote a
candidate; silently retry failures; add acoustics or classifier evaluation; add
production dashboard code.

## 11. Success criteria

1. Dry run completes 10 fake candidates with no API/solver call.
2. Stop rules (10 runs, 4 core-hours, 3 strikes) enforced and recorded.
3. Resume preserves state and avoids duplicates; force archives.
4. Every attempt is recorded in M2 schema v2 with provenance and failure reason.
5. Best-candidate registry ranks only valid candidates on a documented metric.
6. Geometry-only campaigns explicitly state no ranking was possible.
7. Evaluator authority preserved; no agent-supplied validity accepted.
8. Full suite passes; no real API/solver call in tests; no secrets committed.

## Implementation outcome (2026-12-12)

M6 is implemented and verified. All tests used fake proposer/evaluator/generator;
**no OpenCode API call and no solver run occurred during verification**.

| Result | Evidence |
|---|---|
| Full suite | 208 passed, 1 skipped, 8 subtests (418.9 s) |
| Stop rules | 10-run cap, 4 core-hour cap, and 3-strike stop enforced and recorded |
| Failure policy | every attempt recorded in M2 schema v2; failures preserved, no silent retry |
| Resume | state persists spent budget/strikes; rerun adds no duplicate records |
| Registry | valid-only, metric-based best candidate; geometry-only states no ranking |
| CLI | `--dry-run` deterministic; real mode requires env-configured API and evaluator |

The best-candidate registry is not a promotion; final approval remains M7.

## 12. Out of scope (deferred)

- Acoustic evaluation (M4A).
- Production live dashboard (M7).
- Structural/manufacturing review and final human approval (M7).
- Model training or fine-tuning.
- Unlimited campaigns or budget escalation.

## 13. Open questions

1. Confirm the metric priority per evaluator (recommended: efficiency for CFD,
   `cl_max` for XFOIL, none for geometry-only).
2. Confirm that a strike resets only on a *valid improving* candidate.
3. Confirm the core-hour estimates per evaluator (recommended 4.0 CFD / 0.01
   geometry and XFOIL).
