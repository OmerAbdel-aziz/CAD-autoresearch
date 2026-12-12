# Spec: Deterministic Experiment Engine — Milestone 2 (V1)

Status: implemented — M2 closed 2026-12-12 (dashboard prototype uses FastAPI)
Date: 2026-12-12
Sources: `PROJECT_MASTER.md`, `tasks/PROJECT_PLAN.md`
Code baseline: `fan_autoresearch` at `4c74e75`

## 1. Objective

Add a **deterministic, geometry-only experiment engine** that runs a campaign of
candidate fan designs, evaluates them with the existing geometry/clearance/export
validators, records every attempt, emits an inspectable campaign report, and
provides a **minimal dashboard prototype** for running and viewing experiments.

The user is a researcher running local CAD experiments. Success is a reproducible
research log: every candidate has an authoritative design point, a generated
configuration, a hypothesis, a measurable evaluation with provenance, a
valid/invalid decision, and a lineage back to B0. Failures are preserved.

This milestone is the foundation for M3–M7. It does **not** rank performance, use
an LLM, or evaluate aerodynamics, CFD, acoustics, or manufacturability.

**Project identity:** the main/root project is `fan_autoresearch`. The earlier
`airfoil_classification.ipynb` was a standalone, built-and-tested component and a
step toward this full system. It is preserved and explicitly **not** a geometry
evaluator; M2 introduces no classifier dependency (D19).

**Dashboard prototype (D18):** M2 includes a minimal local dashboard prototype.
The runner and store must first be exposed as a clean Python API (not only a
CLI); the prototype calls that API to launch campaigns and display CAD artifacts
and process state. The production live dashboard is specified in M7. FastAPI and
uvicorn are approved for the prototype; no database, authentication, or
deployment is in M2.

## 2. Assumptions I'm making

Correct these now or approve them with the spec:

1. The experiment store is **file-based JSON** with an index; no database.
2. The campaign budget is **15 experiments**: B0 plus 7 parameters × {low, high}
   (OFAT), as recommended in the approved project plan.
3. The authoritative design point is the **seven adjustable parameters**; all
   other values are fixed. The full `FanConfig` JSON is generated from it.
4. `airfoil.max_camber`, `camber_position`, and `max_thickness` are authoritative
   and continuous. `designation` becomes a derived, non-authoritative label; the
   CAD airfoil is generated from the three explicit values (D1).
5. B0 stays **byte-identical**: `configs/baseline_b0.json` is not edited, its
   geometry hash stays `sha256:4b784399588b6537fb9993bc71a623c5ac99bed1cc5824b0b83816786aa3b264`,
   and its artifacts keep their current paths.
6. Candidates rejected before CAD (invalid generated config) still count as
   experiments and are preserved with a `config_invalid` failure reason.
7. Engine code lives in `fan_autoresearch/engine/`; `fan_autoresearch/experiments/`
   remains data-only (plus the existing B0 record).
8. Generated CAD artifacts for all candidates are retained locally on disk
   (~15 × 16 MB); they stay git-ignored.
9. `fan_autoresearch` is the main/root project; the earlier classifier is a
   built-and-tested component, preserved and not an evaluator (D19).
10. The dashboard prototype is local FastAPI + uvicorn plus static HTML/JS;
    `httpx` is used only for automated tests. No database, auth, or deployment.
11. No file moves: the notebook stays at its current path for now.

## 3. Capability map (approved build order)

| Module id | Responsibility | Depends on |
|---|---|---|
| `design-space` | Load bounds, mutate authoritative point, recompute derived fields | — |
| `experiment-store` | Record schema, atomic writes, index, query, resume | — |
| `evaluator-contract` | Evaluator protocol + geometry adapter | — |
| `campaign-runner` | OFAT enumeration, execution, decisions, report | all three |
| `dashboard-prototype` | Local UI: launch campaigns, display artifacts and process state | `campaign-runner`, `experiment-store` |

Build order: `design-space` → `experiment-store` → `evaluator-contract` →
`campaign-runner` → `dashboard-prototype`. This matches the slice order in
`tasks/PROJECT_PLAN.md`.

## 4. Architecture and module boundaries

```
fan_autoresearch/
  config.py                       # existing; extended so designation is a label
  configs/baseline_b0.json        # UNCHANGED
  configs/design_space_b0.json    # NEW: bounds + fixed params + derivation rules
  cad/airfoil.py                  # extended: build from explicit m, p, t
  cad/blade.py                    # uses explicit airfoil params, not designation
  cad/generator.py                # add generate_design(); B0 wrapper unchanged
  engine/
    design_space.py               # load/validate bounds, mutate, derive
    evaluator.py                  # protocol, EvaluationResult, geometry adapter
    store.py                      # experiment records, index, query, resume
    campaign.py                   # OFAT strategy, runner, report
  dashboard/
    server.py                     # FastAPI app + API bridge to runner/store
    static/index.html, app.js     # minimal UI
  scripts/run_campaign.py         # NEW CLI
  scripts/serve_dashboard.py      # NEW: local dashboard prototype server
  experiments/                    # data only: B0/, index.json, C1/, C1/C1-001/...
  exports/                        # git-ignored CAD artifacts per experiment
  tests/                          # new pure tests + small FreeCAD integration
```

`generate_baseline()` stays the public B0 interface. New code calls
`generate_design(config_path, output_dir, experiments_dir, ...)`, which reuses
the existing CAD/validation/export path with explicit directories.

## 5. Design space (machine-readable)

`configs/design_space_b0.json`:

```json
{
  "schema_version": "design-space-v1",
  "baseline_config": "baseline_b0.json",
  "strategy": "ofat",
  "fixed_parameters": {
    "rotor.diameter_mm": 36.0,
    "rotor.blade_count": 5,
    "operating.rpm": 5000.0,
    "operating.supply_voltage_v": 12.0,
    "blade.station_fractions": [0.0, 0.25, 0.5, 0.75, 1.0]
  },
  "parameters": [
    {"id": "airfoil.max_camber", "path": "airfoil.max_camber", "min": 0.02, "max": 0.06, "unit": "fraction"},
    {"id": "airfoil.max_thickness", "path": "airfoil.max_thickness", "min": 0.08, "max": 0.16, "unit": "fraction"},
    {"id": "airfoil.camber_position", "path": "airfoil.camber_position", "min": 0.30, "max": 0.50, "unit": "fraction"},
    {"id": "blade.root_pitch_deg", "path": "blade.root_pitch_deg", "min": 25.0, "max": 45.0, "unit": "deg"},
    {"id": "blade.tip_pitch_deg", "path": "blade.tip_pitch_deg", "min": 10.0, "max": 30.0, "unit": "deg"},
    {"id": "blade.root_chord_mm", "path": "blade.root_chord_mm", "min": 7.0, "max": 11.0, "unit": "mm"},
    {"id": "blade.tip_chord_mm", "path": "blade.tip_chord_mm", "min": 4.0, "max": 7.0, "unit": "mm"}
  ],
  "derived_fields": [
    "airfoil.designation",
    "blade.stations",
    "rotor.diameter_mm",
    "rotor.hub_diameter_mm"
  ]
}
```

Rules:

- The design space declares **bounds only**; baseline values are read from
  `baseline_config` and validated to lie within bounds. No duplicated baseline
  numbers that can drift.
- All seven bounds must match `PROJECT_MASTER.md` §3.
- Fixed parameters are copied from B0 and cannot be mutated by a campaign.
- `airfoil.max_camber` minimum is 2%, so `parse_designation`'s old
  "camber position must be 0 when camber is 0" constraint no longer applies to
  generated candidates.

## 6. Config mutation and derived-field rules

A single mutation function is the only way to change a design point:

```python
point = mutate(baseline_point, "airfoil.max_camber", 0.02)
config = build_config(point)          # full FanConfig, derived fields recomputed
result = evaluator.evaluate(config, artifacts_dir)
```

Authoritative: the seven parameters above.

Derived, recomputed on every mutation:

| Field | Rule |
|---|---|
| `airfoil.designation` | Informational label only. For B0 keep `"4412"`. For candidates emit `m{X}-p{Y}-t{Z}` (percentages, two decimals). CAD must not use it to rebuild the airfoil. |
| `blade.stations` | Recompute each entry from `blade.station_fractions` with `linear_interpolate(root, tip, fraction)` for radius, chord, and pitch. The explicit `stations` array is output, never authoritative input. |
| `rotor.diameter_mm` | Fixed at 36.0 mm; equals `2 × blade.tip_radius_mm`. |
| `rotor.hub_diameter_mm` | Fixed at 14.0 mm; equals `2 × blade.root_radius_mm`. |

Required changes to existing code:

- `airfoil.build_airfoil()` accepts explicit `max_camber`, `camber_position`,
  `max_thickness` (add a new entry point; keep `parse_designation` for
  compatibility/tests).
- `blade.build_blade_sections()` passes the explicit airfoil values instead of
  `config.airfoil.designation`.
- `config.parse_config()` treats `designation` as a label: B0's `"4412"` remains
  valid; candidate labels are accepted; the old digit-consistency rejection is
  replaced by recomputation. Tests that assert designation mismatch must be
  updated to assert the new label semantics.
- `geometry_hash()` and `config_to_dict()` keep their current canonicalization.
  B0's raw config is unchanged, so its hash must not change.

A generated config that fails `parse_config()` (e.g., minimum section thickness
below 0.6 mm, negative root gap, axial clearance) is **not** sent to CAD; it is
recorded as `config_invalid`.

## 7. Evaluator interface contract

```python
@dataclass(frozen=True)
class EvaluationResult:
    status: str                       # "pass" | "fail"
    checks: tuple[dict, ...]
    measurements: dict
    limitations: tuple[str, ...]
    failure_reason: list[str] | None
    provenance: dict                  # name, version, protocol_version,
                                      # settings, tool_versions

class Evaluator(Protocol):
    name: str
    version: str
    protocol_version: str
    def evaluate(self, config: FanConfig, artifacts_dir: Path) -> EvaluationResult: ...
```

`GeometryEvaluator` is the first implementation: it reads the generated
`validation.json` and converts checks, measurements, limitations, and generator
provenance into `EvaluationResult`. M3 (XFOIL), M4 (CFD), and M4A (acoustics)
must be able to implement the same protocol without changing the campaign runner.

The evaluator grades; the campaign runner records. The runner never decides
validity itself.

## 8. Experiment store schema and resume

Store layout:

```
fan_autoresearch/experiments/
  B0/experiment.json                 # existing baseline, UNCHANGED
  index.json                         # campaign and experiment index
  C1/campaign.json                   # design-space snapshot, budget, strategy
  C1/C1-001/experiment.json
  C1/C1-001/config.json              # generated full config
  C1/C1-001/validation.json          # copy of validation report
  ...
```

Experiment record (extends the existing `experiment.json` schema, version `2.0`):

| Field | Meaning |
|---|---|
| `experiment_schema_version` | `"2.0"` |
| `experiment_id`, `campaign_id`, `parent_experiment` | Identity and lineage; B0 is parent of all direct OFAT variants |
| `strategy`, `hypothesis` | `"ofat"` plus deterministic generated hypothesis text |
| `parameter_changes` | `{path: {"from": baseline, "to": candidate}}` |
| `authoritative_parameters` | The seven design-point values |
| `configuration` | Generated full config (or a digest plus `config.json` path) |
| `geometry_hash` | From existing `geometry_hash()` |
| `evaluator` | name, version, protocol version, settings, tool versions |
| `validation_status`, `decision` | `"passed"/"failed"`, `"valid"/"invalid"` |
| `failure_reason` | Structured reason for `config_invalid`, `cad_failed`, or `validation_failed` |
| `metrics`, `checks`, `limitations` | From `EvaluationResult` |
| `artifacts` | Relative paths to CAD artifacts |
| `created_at`, `completed_at` | Wall-clock timestamps, excluded from hashes |

Semantics:

- All writes use the existing atomic `write_json_atomic()`.
- IDs are deterministic: `C1-001` … `C1-014`; B0 remains `B0`.
- `query(status=...)` and `resume(campaign_id)` work from records + index.
- Resume skips `completed` and `failed` experiments; it never deletes or
  silently retries them. An explicit retry requires a new campaign ID.
- Re-running a completed campaign with the same design space produces **no new
  records** and identical decisions and hashes. `--force` archives the campaign
  directory with the existing UTC backup convention and reruns.

## 9. Campaign strategy and decision rule

OFAT enumeration:

1. Start from B0.
2. For each parameter in sorted `id` order, create a low variant (bound `min`)
   and a high variant (bound `max`), with all other parameters at baseline.
3. Execution order is deterministic: parameters sorted by id, low before high.
4. Generated hypothesis: `"OFAT: <path> from <baseline> to <level> (<low|high> bound)"`.
   No LLM involvement.

Decision rule (D2):

- `valid` if and only if `EvaluationResult.status == "pass"`.
- `invalid` otherwise, with a preserved failure reason.
- There is no "best" candidate and no proxy score. The campaign report states
  explicitly that **no aerodynamic or acoustic ranking was performed**.

Failure classes:

| Class | Stage | Behavior |
|---|---|---|
| `config_invalid` | before CAD | Record parameters, derivation result, and validation errors; no CAD artifacts |
| `cad_failed` | FreeCAD generation | Record exception details; preserve any partial artifacts |
| `validation_failed` | evaluator | Record validation.json, artifacts, and failure checks |

## 10. Determinism and idempotency

- Canonical config serialization: sorted keys, compact separators, no timestamps
  in hashed content (reuse `geometry_hash()`).
- B0 hash must remain `sha256:4b784399…` after all refactoring.
- Record hashes and decisions are independent of wall-clock time.
- Tool versions (Python, FreeCAD, generator) are recorded in provenance but not
  hashed; cross-version reproducibility is out of scope (D8).
- Campaign output order and IDs are stable across processes.
- Atomic writes and resume guarantee an interrupted campaign leaves a valid
  partial store, never a half-written record.

## 11. Commands

Set the CAD environment once per shell (verified on this machine):

```bash
FAN_CAD_ENV=/home/omer/miniconda3/envs/fan-cad
export PYTHONPATH="$FAN_CAD_ENV/lib${PYTHONPATH:+:$PYTHONPATH}"
```

```bash
# Pure validation / planning, no FreeCAD:
python3 fan_autoresearch/scripts/run_campaign.py --dry-run
python3 fan_autoresearch/scripts/validate_baseline.py \
  --report fan_autoresearch/exports/B0/validation.json

# Full campaign (FreeCAD):
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/run_campaign.py \
  --design-space fan_autoresearch/configs/design_space_b0.json \
  --campaign C1

# Resume an interrupted campaign:
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/run_campaign.py --resume C1

# Archive and rerun a campaign (never delete):
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/run_campaign.py --force C1

# One-time approved dependency install in the isolated CAD env only:
"$FAN_CAD_ENV/bin/python" -m pip install fastapi uvicorn httpx

# Local dashboard prototype:
"$FAN_CAD_ENV/bin/python" fan_autoresearch/scripts/serve_dashboard.py \
  --experiments-dir fan_autoresearch/experiments --port 8765

# Tests:
PYTHONPATH=. python3 -m unittest discover -s fan_autoresearch/tests -p 'test_*.py'
"$FAN_CAD_ENV/bin/python" -m pytest fan_autoresearch/tests -v
```

`--dry-run` emits the 15 planned authoritative points, derived configurations,
geometry hashes, and config-level validity without invoking FreeCAD.

## 12. Tech stack and project structure

- Python 3.11+ stdlib for engine code; FastAPI + uvicorn for the dashboard
  prototype; httpx for automated tests.
- Reuse existing FreeCAD 1.1.3 generator, validators, and atomic JSON writer.
- Approved new dependencies: FastAPI, uvicorn, httpx (tests). No database,
  authentication, deployment, or other web framework.
- Test framework: existing `unittest` + `pytest` suite.

## 13. Code style

Follow existing conventions: snake_case functions, frozen dataclasses for value
objects, `ConfigError`/`GenerationError` style exceptions, function-local
FreeCAD imports, stdlib-only pure modules, atomic JSON writes.

Example of the intended API shape:

```python
point = mutate(baseline_point, "airfoil.max_camber", 0.02)
config = build_config(point)
assert config.airfoil.designation != "4412"   # derived label, not authority
result = evaluator.evaluate(config, artifacts_dir)
record = store.record(config, result, hypothesis=generated_hypothesis)
```

## 14. Testing strategy

- **Pure tests** (no FreeCAD): design-space validation, bounds, mutation,
  derived-field recomputation, B0 hash stability, OFAT enumeration (15 items,
  deterministic order), record schema, atomic writes, index, query, resume,
  idempotent rerun, evaluator protocol with a fake evaluator.
- **Dashboard tests** (no browser required): API bridge starts a campaign
  against a fake runner; progress, decisions, failures, and artifact links
  render correctly; FastAPI TestClient (httpx) smoke test.
- **Integration tests** (FreeCAD): small campaign of 3 candidates including at
  least one invalid; verify CAD artifacts, validation report, decisions, and
  resume. Full 15-experiment campaign is run once as a verification artifact,
  not on every test run.
- **Regression:** B0 config unchanged; `generate_baseline()` still produces the
  same paths, 45/45 checks, and the recorded geometry hash.
- Integration tests skip explicitly when FreeCAD is unavailable; a skip is not
  a pass.

## 15. Boundaries

**Always:** validate the design space before mutation; validate generated config
before CAD; write artifacts atomically; preserve failures; record evaluator
provenance; deterministic ordering; run tests after each slice; report actual
FreeCAD status.

**Ask first:** change B0 parameters or the evaluator protocol after approval;
install any package beyond approved FastAPI/uvicorn/httpx; move the notebook;
add dependencies to the notebook environment; push to a remote; change the git
policy. (Logical commits without push are pre-approved by D6.)

**Never:** edit or move the notebook; fabricate evaluation results; use the
classifier to score geometry; claim performance/ranking; promote invalid
geometry; delete failed experiments; collapse M2 into M3+; add an LLM, CFD,
acoustics, database, or production-dashboard dependency. The M2 dashboard is a
local prototype over the headless API only.

## 16. Success criteria

1. `design_space_b0.json` loads, validates, and matches the bounds in
   `PROJECT_MASTER.md` §3.
2. Mutation recomputes designation and stations; B0 is byte-identical and its
   geometry hash remains `sha256:4b784399…`.
3. OFAT produces exactly 15 deterministic candidates in documented order.
4. The evaluator protocol is defined; a geometry adapter and a fake evaluator
   both satisfy it; the runner needs no changes to add M3/M4 evaluators.
5. Store writes atomic records; query and resume work; rerunning produces no
   duplicates and identical decisions/hashes; `--force` archives.
6. A full campaign completes with invalid candidates preserved and no invalid
   geometry promoted.
7. Decisions are `valid`/`invalid` only; the report explicitly denies
   performance ranking.
8. Pure tests pass without FreeCAD; integration tests pass or skip honestly;
   B0 regression passes 45/45.
9. No new dependencies and no changes to the notebook or original README.
10. A local dashboard prototype can launch a campaign through the runner API and
    display CAD artifacts and process state; it uses no database, auth, or
    deployment stack.
11. The campaign runner and store are usable as a Python API independent of the
    CLI, so the M7 production dashboard can build on them.
12. No LLM, CFD, acoustics, database, or production-dashboard code exists in M2.

## Implementation outcome (2026-12-12)

M2 is implemented and verified. All success criteria above are met.

| Result | Evidence |
|---|---|
| Full suite | 132 passed, 4 subtests passed (`pytest`, 390.4 s) |
| Pure suite | 130 tests run in base Python; FreeCAD/FastAPI tests skip or pass as available |
| Full campaign | 15 experiment points: 11 valid, 3 config-invalid, 0 CAD failures, 0 validation failures |
| Failures preserved | 14 v2 records in the store; config-invalid candidates retained with reasons |
| Idempotency | Rerunning the campaign produced the same summary and no new CAD executions |
| Resume | Interrupted campaign resumes with only pending experiments |
| Dashboard | FastAPI endpoints list campaigns/experiments/artifacts, launch campaigns, and serve a static UI |
| B0 regression | Geometry hash unchanged: `sha256:4b784399…`; artifacts still pass 45/45 |

Dependencies installed only in the isolated `fan-cad` environment: FastAPI 0.168.0,
uvicorn 0.56.0, httpx 0.29.0. The notebook environment was not modified.

## 17. Out of scope (deferred)

- LLM hypothesis generation and agent guardrails (M5).
- Aerodynamic/CFD/acoustic evaluation and performance ranking (M3, M4, M4A).
- Search beyond OFAT, budgets, and autonomous stopping rules (M6).
- Production live dashboard for CAD artifacts and process visibility — M7 spec;
  M2 includes a local prototype only (D18).
- Database storage; revisit only if M6 scale demands it.
- Structural/manufacturing validation, fillets, mounting, tolerances (M7).
- Changing baseline parameters or adding CAD cosmetics.

## 18. Resolved decisions (from the M2 build)

1. **Designation label format:** `m{X}.{XX}-p{Y}.{YY}-t{Z}.{ZZ}` with
   percentages to two decimals; B0 keeps `"4412"`.
2. **Config-invalid experiments** are preserved as failed records with reasons.
3. **Artifact retention:** all candidate CAD artifacts stay on disk and are
   git-ignored; the full campaign used ~166 MB.
4. **Dashboard (D18):** local FastAPI prototype in M2; production live dashboard
   remains in the M7 spec.
5. **M2 scope:** 15-experiment OFAT campaign and file-based store, as approved.
6. **Notebook location:** no move; it stays at the repo root as an earlier,
   built-and-tested component of the main `fan_autoresearch` system.
