# Spec: Final Engineering Review — Milestone 7 (V1)

Status: implemented — M7 closed 2026-12-13
Date: 2026-12-13
Sources: `PROJECT_MASTER.md`, `tasks/PROJECT_PLAN.md`, M1–M6 specs
Code baseline: `cad_autoresearch` at `03d1654`

## 1. Objective

Deliver the **final engineering review**: a baseline-vs-optimized report, final
CAD exports, an FDM-prototype manufacturing/structural assessment, a production
live dashboard for viewing CAD artifacts and the whole experiment process, and
an explicit **human approval gate**. No design is promoted without that approval.

This is the final milestone of the current roadmap. It does not add new
evaluators, optimization, or model training.

Decision locked: **FDM polymer prototype** for the manufacturing review.

## 2. Assumptions I'm making

Correct these now or approve them with the spec:

1. FDM process: 0.4 mm nozzle, 0.2 mm layer height, polymer (PLA/PETG); these are
   review assumptions, not validated process capabilities.
2. Structural review is geometric/printability screening only: minimum feature
   size, wall thickness, layer-height ratios, blade-root continuity, and
   clearances. No FEA, no fatigue life, no strength claim without physical test.
3. The baseline tip section (~0.66 mm) is below a typical printable wall and is
   reported as a limitation, not silently altered.
4. "Optimized" means the best valid candidate in the M6 registry under its
   documented evaluator metric; it is not a commercial or validated design.
5. The production dashboard reuses the M2 FastAPI prototype pattern, serves real
   artifacts/process records, and adds an approval gate; no new framework.
6. CAD artifact viewing uses existing rendered previews plus downloadable
   STEP/STL/FCStd; an in-browser 3D viewer is a separate open question.
7. Human approval is recorded with reviewer identity, timestamp, candidate hash,
   and rationale; approval never implies physical validation.
8. Final exports are copied to a `final/` directory with the report, not
   overwritten into baseline artifacts.

## 3. Commands

```bash
# Pure report + FDM screening (no CAD/FastAPI):
PYTHONPATH=. python3 cad_autoresearch/scripts/finalize_review.py --dry-run

# Real report from M6 registry and store:
python3 cad_autoresearch/scripts/finalize_review.py --campaign A2

# Production dashboard:
python3 cad_autoresearch/scripts/serve_final_dashboard.py --port 8765

# Human approval (explicit, after review):
python3 cad_autoresearch/scripts/approve.py --campaign A2 --reviewer <name> \
  --candidate <experiment-id> --rationale "<reason>"
```

Tests:

```bash
PYTHONPATH=. python3 -m unittest discover -s cad_autoresearch/tests -p 'test_*.py'
```

`--dry-run` must not export CAD or write approval records.

## 4. Project structure

```
cad_autoresearch/
  review/
    __init__.py
    compare.py          # baseline vs best-candidate report (pure)
    fdm.py              # FDM printability screening (pure)
    approval.py         # human approval record (pure)
    final_dashboard.py  # production dashboard app
  configs/review_b0.json
  scripts/finalize_review.py
  scripts/serve_final_dashboard.py
  scripts/approve.py
  final/                # exported final design + report (git-ignored)
  tests/
    test_review_compare.py
    test_review_fdm.py
    test_review_approval.py
```

## 5. Review contract

### Baseline-vs-optimized report

```python
def build_comparison(
    baseline_id: str, registry: Registry, root: Path
) -> dict[str, Any]:
    ...
```

Includes: candidate IDs, geometry hashes, design-space deltas, evaluator
metrics with units and provenance, validity/decision history, failure inventory,
and a limitations section. No fabricated values; missing data is marked missing.

### FDM screening

```python
def screen_fdm(config: FanConfig, measurements: Mapping[str, Any]) -> dict[str, Any]:
    ...
```

Checks: min section thickness vs nozzle/layer guidance, hub-blade root embed,
rotor/housing clearance, axial fit, and overhang/support flags. Returns pass,
warn, or fail per check with measured values. A fail is reported, not repaired.

### Approval record

```python
def approve(
    root: Path, reviewer: str, candidate: str, rationale: str, registry: Registry
) -> dict[str, Any]:
    ...
```

Requires: non-empty reviewer/rationale, candidate exists in registry with
`decision == "valid"`, and no prior approval for a different candidate unless
explicitly superseded. Writes `final/approval.json` atomically.

## 6. Production dashboard scope

- Campaign list and timeline: proposals, hypotheses, decisions, failures,
  budgets, stop reasons, and best-candidate registry.
- Artifact viewer: preview PNG inline, STEP/STL/FCStd/validation downloads,
  comparison report link, and approval status.
- Read-only by default; run/approve actions require explicit CLI or a clearly
  labeled UI control that writes an approval record.
- No new database, no auth system, no cloud deployment; local service only.

## 7. Testing strategy

- **Compare tests:** deterministic report; missing metrics marked; no ranking
  for geometry-only.
- **FDM tests:** thin-tip warning, valid baseline values, no silent geometry edits.
- **Approval tests:** rejects invalid candidate, empty reviewer/rationale, and
  duplicate conflicting approval; records correct hash.
- **Dashboard tests:** endpoints serve artifacts/report/approval; no real CAD
  generation in tests.

## 8. Code style

Frozen dataclasses for values, stdlib-only pure modules, atomic JSON via
`write_json_atomic`, explicit limitations, no secrets, no hardcoded B0 values
outside config.

## 9. Boundaries

**Always:** label measurements vs assumptions; preserve failures; export final
CAD only after approval; report actual tool status.

**Ask first:** approving a design, exporting final CAD, changing review assumptions,
installing anything, pushing to remote.

**Never:** edit the notebook; fabricate performance; claim FEA/strength; promote
automatically; use the classifier as an evaluator; add acoustics evaluation;
overwrite baseline artifacts.

## 10. Success criteria

1. Dry-run report is deterministic and does not export CAD or approval.
2. Baseline-vs-optimized report includes real records, metrics, provenance, and
   limitations; missing data is explicit.
3. FDM screening reports the thin tip section as a warning/failure, not a fix.
4. Approval requires valid candidate, reviewer, rationale, and candidate hash.
5. Final CAD exports are written only to `final/` and only after approval.
6. Production dashboard shows artifacts, process timeline, and approval status.
7. Full suite passes; no new evaluator, classifier use, or fabricated result.
8. Human approval is recorded and reversible only by explicit supersession.

## Implementation outcome (2026-12-13)

M7 is implemented and verified. No new evaluator, classifier use, or CAD export
occurred during verification.

| Result | Evidence |
|---|---|
| Full suite | 223 passed, 1 skipped, 10 subtests (811.5 s) |
| Comparison | deterministic baseline-vs-best report; missing metrics explicit |
| FDM screening | thin tip reported as failure; no geometry edits; no strength claim |
| Approval | valid candidate, reviewer, rationale, hash, conflicts/supersession enforced |
| Dashboard | final report/approval endpoints, artifact access, main page |
| CLI | `finalize_review.py --dry-run` deterministic; no final export written |

Final design promotion still requires the explicit human approval record; this
milestone builds the gate but does not approve a design.

## 11. Out of scope (deferred)

- Physical testing, FEA, fatigue, or commercial manufacturing validation.
- Acoustic measurement/simulation (M4A).
- New optimizers, models, or datasets.
- Cloud deployment or multi-user authentication.
- In-browser 3D viewer unless separately approved.

## 12. Open questions

1. Is an in-browser 3D CAD viewer required, or are preview PNG + downloads enough?
2. Who is the approver identity source (plain name string vs authenticated user)?
3. Which final export set is required: FCStd + STEP + STL + report, or a subset?
