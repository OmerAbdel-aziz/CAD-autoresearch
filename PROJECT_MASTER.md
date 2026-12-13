# PROJECT MASTER — Autonomous Fan Engineering Research System

> **Purpose of this file:** session-independent handoff. Any new agent or human
> should read this before planning or coding. It records the project's intent,
> the *verified* current state, the milestone roadmap, the open decisions, and
> the correct next move. It follows the lifecycle of
> [`addyosmani/agent-skills`](https://github.com/addyosmani/agent-skills):
> **DEFINE → PLAN → BUILD → VERIFY → REVIEW → SHIP**.
>
> **Last verified:** 2026-12-12 (M1 close-out; code, artifacts, and the full
> FreeCAD suite inspected directly).
> **Do not trust this file over the code.** Re-verify with the commands in
> §12 before acting.

---

## 1. What we are building (the intent)

An **autonomous AI engineering research system**, inspired by
[Karpathy's autoresearch](https://github.com/karpathy/autoresearch), applied to
**physical design** instead of ML training.

The product is **not** a CAD generator, a text-to-CAD chatbot, or a one-shot
optimizer. The product is the **experiment loop**:

```
AI proposes → CAD generator creates → engineering tools evaluate
→ experiment engine judges → results recorded → AI learns → repeat
→ human approves the final design
```

**Project identity:** the repository's main project is **CAD-autoresearch**
(package `cad_autoresearch`) — the autonomous fan engineering research system.
It was renamed from `fan_autoresearch` on 2026-12-12; the geometry hash keeps
the legacy namespace so B0's recorded hash remains unchanged. The earlier
`airfoil_classification.ipynb` was a **standalone, built-and-tested component**
and a step toward this system; it remains preserved and is explicitly **not** an
evaluator of new geometry. We are now heading toward the full system, not away
from it. Any future use of the classifier's data or model inside the loop needs
its own spec and must not violate evaluator independence.

Central principles:

- A researcher changes a **controlled** set of parameters.
- Every experiment has a **measurable objective** and an **explicit decision rule**.
- Experiments are **independent, reproducible, and preserved** — including failures.
- Successful changes are kept; unsuccessful ones are rejected from the current
  best but **never deleted from history**.
- The loop repeats; the researcher learns from prior experiments.
- The **experiment engine is the heart**; the LLM is only one replaceable component.

### What makes it different

| Naive alternative | Why ours is different |
|---|---|
| CAD-from-prompt tool | We produce inspectable CAD **and** a reproducible research log with lineage. |
| Chatbot that "designs" | An independent, replaceable evaluator and a fixed decision rule judge every candidate. |
| Black-box optimization | Every experiment is inspectable: what changed, why, expected, actual, accepted/rejected. Failures are retained. |
| ML surrogate | The existing notebook is **not** allowed to score new 3D geometry. |

### Non-negotiable engineering integrity

- Never fabricate evaluation results.
- Never confuse **CAD validity** with **physical performance**.
- Never claim a 2D airfoil analysis proves full-fan performance.
- Never claim the classifier evaluates arbitrary CAD geometry.
- Never promote invalid geometry.
- Never overwrite the baseline.
- Never silently modify engineering constraints.
- Preserve unsuccessful experiments.
- Record exact configurations and evaluation settings.
- Distinguish measured results, estimates, assumptions, and illustrative examples.
- Final design acceptance stays **under human control**.

---

## 2. Repository: main system and earlier component

| Role | Path | Status | Meaning |
|---|---|---|---|
| **Main system** | `cad_autoresearch/` | **M1, M2 and M3 complete and cleanly closed (2026-12-12)** | The autonomous fan research system being built here. |
| **Earlier standalone component** | `airfoil_classification.ipynb`, `README.md` | **Preserved, untouched** | A built-and-tested self-noise classifier that was a step toward the main system; not a geometry evaluator. |

`cad_autoresearch` is the root project. The classifier is an earlier component
of the same effort, not a separate project (§1).

Rules for the original layer:

- Do **not** edit or replace the notebook.
- Do **not** rewrite existing README content. Append-only links are permitted.
- Do **not** install/upgrade packages in the notebook's environment.
- The classifier's outputs are **not** engineering evidence for new geometry.

Git state (verified 2026-12-12):

- Base history: `c32a90c complete notebook` (original notebook + README).
- M1 close-out commits:
  - `61e1df4` chore: ignore regenerable CAD exports and caches
  - `0cfb04e` feat(fan): add deterministic B0 CAD generator and validation (M1)
  - `cb3b237` docs: close out M1 with verified status and corrected commands
  - `e691d00` docs: add whole-project plan for M1 close-out through M7
- This handoff update is committed immediately after those.
- `cad_autoresearch/exports/` and archived runs are ignored; the small
  `cad_autoresearch/experiments/B0/experiment.json` record is tracked.

---

## 3. The engineering problem and baseline (B0)

Initial physical problem: **small axial electronics cooling fan**.

### Baseline (provisional — never present as validated/commercial)

| Parameter | Value |
|---|---:|
| Frame W × H × D | 40 × 40 × 10 mm |
| Duct inner diameter | 38 mm |
| Rotor diameter | 36 mm |
| Hub diameter | 14 mm |
| Blade count | 5 |
| RPM | 5,000 |
| Supply voltage | 12 V |
| Airfoil | NACA 4412 (4% camber @ 40%, 12% thickness) |
| Root / tip radius | 7 / 18 mm |
| Root / tip chord | 9.0 / 5.5 mm |
| Root / tip pitch | 35° / 20° |
| Rotor axis | global +Z; rotor plane XY; blades at 72° |
| Nominal tip clearance | 1.0 mm |

Radial stations (verified in `cad_autoresearch/configs/baseline_b0.json`):

| Station | Radius (mm) | Chord (mm) | Pitch (°) |
|---|---:|---:|---:|
| Root | 7.00 | 9.000 | 35.00 |
| 25% | 9.75 | 8.125 | 31.25 |
| 50% | 12.50 | 7.250 | 27.50 |
| 75% | 15.25 | 6.375 | 23.750 |
| Tip | 18.00 | 5.500 | 20.00 |

The baseline JSON **matches this brief exactly** as of the last verification.

### Design space for the first campaign (M2+)

Adjustable (envisioned):

| Parameter | Min | Baseline | Max |
|---|---:|---:|---:|
| Max camber | 2% | 4% | 6% |
| Max thickness | 8% | 12% | 16% |
| Camber position | 30% | 40% | 50% |
| Root pitch | 25° | 35° | 45° |
| Tip pitch | 10° | 20° | 30° |
| Root chord | 7 mm | 9 mm | 11 mm |
| Tip chord | 4 mm | 5.5 mm | 7 mm |

Fixed initially: frame dimensions, rotor/duct dimensions, blade count, RPM,
supply voltage, number of radial stations.

**This design space is not yet encoded anywhere in the repo.** It is a required
M2 artifact (machine-readable, with bounds and derived-field rules). Decision
D1 (2026-12-12): top-level airfoil parameters are authoritative and continuous;
`designation` and `stations` are derived labels/values.

---

## 4. Milestone roadmap (from the master briefing)

| # | Milestone | Outcome | Status |
|---|---|---|---|
| **M1** | Baseline CAD generation | B0 geometry + validation + exports + conventions | **Complete and cleanly closed (2026-12-12)** |
| **M2** | Deterministic experiment engine | Experiment records, design-space variation, geometry-only evaluation, keep/reject lifecycle, repeatable campaigns, **dashboard prototype** to run and view experiments. **No LLM.** | **Complete and closed (2026-12-12)** |
| **M3** | Aerodynamic evaluation | Real 2D airfoil analysis (e.g. XFOIL), documented operating conditions, reliable metrics | **Complete and closed (2026-12-12)** |
| **M4** | Full fan CFD | Rotor simulation (e.g. OpenFOAM), fan-level performance, convergence/validation criteria | **Complete and closed (2026-12-12)** |
| **M4A** (conditional) | Acoustic evaluation | Aeroacoustic simulation or physical measurement — **never the classifier**; scope decision pending | Not started |
| **M5** | Intelligent research agent | LLM hypotheses using history, trade-off reasoning, evidence-backed proposals | **Complete and closed (2026-12-12)** |
| **M6** | Autonomous optimization campaigns | Full loop, best-candidate maintenance, failure recovery, budgets/stopping rules | **Complete and closed (2026-12-12)** |
| **M7** | Final engineering review | Baseline-vs-optimized report, final CAD, structural/manufacturing review, **human approval** | **Complete and closed (2026-12-13)** |

> **Planning gap:** the evaluation ladder below lists acoustic evaluation as
> level 4, but the original milestone roadmap did not assign it to a milestone.
> `tasks/PROJECT_PLAN.md` proposes a conditional M4A gate before M5; this
> awaits human decision (D11).

Do **not** collapse milestones into one pass. Each must be independently
verifiable before the next begins.

### Evaluation ladder (progressive, replaceable)

1. **Geometric validation** — valid solids, connectivity, thickness, clearances, exports. *(Implemented.)*
2. **Airfoil aerodynamics** — XFOIL-class 2D lift/drag, clearly *not* full-fan performance.
3. **Full-fan CFD** — flow rate, pressure rise, torque, power, convergence.
4. **Acoustic evaluation** — aeroacoustic simulation or physical measurement (never the classifier).

Each evaluator must record methodology, settings, limitations, and actual results.

---

## 5. Verified current state (Milestone 1)

### What works (evidence)

| Piece | Status | Evidence |
|---|---|---|
| JSON loader + validation | ✅ | `baseline_b0.json` validates; invalid configs raise `ConfigError` |
| NACA 4-digit generator | ✅ | Pure stdlib; closed TE, cosine spacing, 81 samples/surface |
| Blade sections + transforms | ✅ | Pitch measured from rotor plane (0° tangential, 90° axial); 50%-chord axis; 1.5 mm root embed |
| Rotor + hub fusion | ✅ | One valid connected rotor solid; volume ≈ 1481.7 mm³ |
| Housing | ✅ | 40×40×10 box minus 38 mm duct; one valid solid; volume ≈ 4658.9 mm³ |
| Validation + clearance | ✅ | **45 checks, 0 failed** |
| Exports | ✅ | FCStd, STEP (combined + rotor + housing), STL, `validation.json`, `experiment.json`, `preview.png` |
| Determinism | ✅ | Fresh `/tmp` regeneration produced **identical** geometry hash `sha256:4b784399…` |
| Pure tests | ✅ | 75 ran, 62 executed, 13 FreeCAD tests skipped |
| Full FreeCAD suite | ✅ (2026-12-12) | 75/75 passed in 160.5 s |

### Measured B0 values (do not round away the honesty)

| Quantity | Value |
|---|---:|
| Tip-station radius | 18.0 mm |
| **Actual rotor envelope radius** | **18.1863 mm** |
| Duct radius | 19.0 mm |
| Nominal tip-station clearance | 1.0 mm |
| **Actual envelope clearance** | **0.8137 mm** |
| Min nominal section thickness | 0.6600 mm |
| Min measured section thickness | 0.6592 mm |
| Rotor/housing common volume | 0.0 mm³ |

Close-out evidence (2026-12-12): B0 was regenerated with `--force` (the previous
run is archived under `20261212T114951Z`, not deleted); the report contains the
current thickness keys; the geometry hash reproduces `sha256:4b784399…`.

**Important:** the nominal 1.0 mm clearance is at the tip *station*. Because
sections are planes tangent to their station cylinders, chordwise offsets push
the actual envelope to ~18.186 mm, so the real envelope clearance is ~0.814 mm.
Both are reported; B0 is **not** silently altered.

### Environment (verified)

- Base `python3`: **3.12.3**; `torch`, `sklearn`, `ucimlrepo` **missing**
  (so the notebook cannot run here as-is — that is acceptable; do not modify it).
- Isolated CAD env `fan-cad`: **Python 3.11.18**, **FreeCAD 1.1.3**,
  pytest 9.2.0, matplotlib 3.11.2, numpy 2.4.6.
- **FreeCAD import caveat:** the env's plain `python` needs
  `PYTHONPATH=/home/omer/miniconda3/envs/fan-cad/lib`; `freecadcmd` works
  directly. `conda run -n fan-cad python …` **fails** to import FreeCAD.
- `.gitignore` excludes `cad_autoresearch/exports/` (~31 MB including the
  archived run), caches, and notebook runtime output; the experiment record is
  tracked.

### Milestone 2 (verified 2026-12-12)

| Piece | Status | Evidence |
|---|---|---|
| Design space + mutation | ✅ | 7 bounded parameters; baseline read from B0; derived label/stations recomputed |
| Experiment store | ✅ | v2 records, index, atomic writes, query, resume, UTC archives |
| Evaluator contract | ✅ | Protocol + geometry adapter + fake evaluator tests |
| OFAT campaign | ✅ | 15 points: 11 valid, 3 config-invalid, 0 CAD failures; failures preserved |
| Idempotency / resume | ✅ | Rerun produced identical summary with no new CAD work; resume runs only pending |
| Dashboard prototype | ✅ | FastAPI endpoints + static UI; run/artifacts/process views |
| Full suite | ✅ | 135 passed, 4 subtests passed (360.7 s) |
| B0 regression | ✅ | Geometry hash unchanged; 45/45 checks |

### Milestone 3 (verified 2026-12-12)

| Piece | Status | Evidence |
|---|---|---|
| `fan-aero` env | ✅ | Python 3.10.22 + conda-forge `libxfoil`; isolated from `fan-cad` and notebook |
| Conditions + coordinates | ✅ | Per-station Re ~2,200–3,500; 21-point AoA sweep; normalized XFOIL `.dat` files |
| Evaluator contract | ✅ | `XfoilEvaluator` satisfies M2 protocol; `--evaluator xfoil-2d` works |
| Real evaluation | ✅ | 5 stations × 21 points; 1 unconverged point preserved as failure |
| Validation | ✅ | geometry pass, symmetry pass (CL ≈ −1.2e−7), reference explicitly skipped |
| Full suite | ✅ | 155 passed, 6 subtests passed (331.1 s) |

### Milestone 4 (verified 2026-12-12)

| Piece | Status | Evidence |
|---|---|---|
| `fan-cfd` env | ✅ | Python 3.11.18 + conda-forge OpenFOAM 2412 |
| Case generator | ✅ | `blockMesh`/`snappyHexMesh`/`simpleFoam` dictionaries; deterministic hashes |
| Real case | ✅ | Tiny case runs through all three solvers; logs preserved |
| Evaluator | ✅ | `OpenFoamEvaluator` satisfies M2 protocol; `--evaluator openfoam-cfd` works |
| Validation | ✅ | convergence/mesh/fan-law/reference checks; missing pairs explicitly skipped |
| Full suite | ✅ | 173 passed, 1 skipped, 8 subtests (421.7 s) |

### Milestone 5 (verified 2026-12-12)

| Piece | Status | Evidence |
|---|---|---|
| Proposal schema | ✅ | bounds, evidence, unknown fields and model decisions enforced |
| History context | ✅ | deterministic store-derived context; no binaries in prompts |
| Proposer | ✅ | guarded proposals; rejections preserved; fake responder only |
| Replay | ✅ | record/restore with match and explicit mismatch detection |
| OpenCode client | ✅ | env-only config; mocked transport; no secrets committed |
| Full suite | ✅ | 193 passed, 1 skipped, 8 subtests (438.8 s) |

No real API call was made; endpoint/model, token cap, and temperature remain open.

### Milestone 6 (verified 2026-12-12)

| Piece | Status | Evidence |
|---|---|---|
| Budgets/stops | ✅ | 10 runs, 4 core-hours, 3 strikes; recorded stop reasons |
| Registry | ✅ | valid-only, metric-based best candidate; geometry-only states no ranking |
| Runner | ✅ | full loop with fakes; failures preserved; resume without duplicates |
| CLI | ✅ | `--dry-run` deterministic; real mode requires env-configured API/evaluator |
| Full suite | ✅ | 208 passed, 1 skipped, 8 subtests (418.9 s) |

No real API/solver call occurred during M6 verification; final promotion remains M7.

### Milestone 7 (verified 2026-12-13)

| Piece | Status | Evidence |
|---|---|---|
| Comparison | ✅ | deterministic baseline-vs-best report; missing metrics explicit |
| FDM screening | ✅ | thin tip reported as failure; no geometry edits; no strength claim |
| Approval | ✅ | valid candidate, reviewer, rationale, hash, supersession enforced |
| Dashboard | ✅ | report/approval endpoints, artifact access, main page |
| Full suite | ✅ | 223 passed, 1 skipped, 10 subtests (811.5 s) |

M7 builds the human approval gate; approving an actual final design remains a
human decision and has not occurred.

### Demo frontend (verified 2026-12-13)

| Piece | Status | Evidence |
|---|---|---|
| Landing page | ✅ | concept, loop, proof strip, CTA, OpenCode-style footer |
| Dashboard | ✅ | evidence card + Three.js viewer loading the real candidate STL |
| Live run | ✅ | geometry-only candidate updates card and viewer from the new record |
| Full suite | ✅ | 236 passed, 1 skipped, 10 subtests (494.9 s) |

---

## 6. Known defects / debt (state after M7 close-out)

Resolved at close-out (2026-12-12):

1. **Stale B0 artifacts** — regenerated with `--force`; the previous run is
   archived, not deleted. `validation.json` now contains
   `min_nominal_section_thickness_mm` and
   `min_measured_section_thickness_mm`.
2. **Wrong README command** — docs now use the verified
   `PYTHONPATH=<env>/lib <env>/bin/python` invocation; `freecadcmd` is documented
   as the generator fallback.
3. **No `.gitignore`** — added; exports, archived runs, caches, and notebook
   `models/` output are ignored. `experiments/B0/experiment.json` is tracked.
4. **Docs lag reality** — M1 spec, plan, and todo now reflect verified status and
   measured values.

Resolved with M2:

5. **Derived-field recomputation** — implemented in `engine/design_space.py`;
   designation and stations are recomputed from authoritative parameters and
   validated before CAD.
6. **No objective function** — M2 deliberately uses valid/invalid only (D2);
   performance ranking remains deferred to M3 and is explicitly denied in the
   campaign report.

Still open for the project:

7. **No acoustic milestone** — the evaluation ladder lists acoustics but the
   original roadmap did not assign it. See the M4A proposal in §4 and
   `tasks/PROJECT_PLAN.md`.

---

## 7. What exists where (file map)

```
.gitignore                            ← ignores exports, archived runs, caches
PROJECT_MASTER.md                     ← this handoff
README.md                             ← original project (append-only edits allowed)
airfoil_classification.ipynb          ← DO NOT EDIT
spec/SPEC-cad-autoresearch-M1.md      ← M1 spec (implemented; close-out recorded)
tasks/plan-M1.md, tasks/todo-M1.md    ← archived M1 plan/checklists (complete)
tasks/plan.md, tasks/todo.md          ← active M2 plan and task list
tasks/PROJECT_PLAN.md                 ← whole-project plan M1–M7 + decision register

cad_autoresearch/
  __init__.py                         ← version 0.1.0, GENERATOR_NAME
  config.py                           ← dataclasses + validation (stdlib only)
  configs/baseline_b0.json            ← single source of truth for B0
  cad/airfoil.py                      ← NACA 4-digit math (no FreeCAD)
  cad/blade.py                        ← stations, pitch basis, sections, root embed
  cad/rotor.py                        ← hub + blade fusion
  cad/housing.py                      ← frame minus duct
  cad/generator.py                    ← orchestration, exports, experiment record
  cad/freecad_runtime.py              ← availability/version detection
  evaluation/geometry_validator.py    ← solid/bbox/volume/thickness/export checks
  evaluation/clearance_validator.py   ← nominal + envelope + axial clearance
  evaluation/report.py                ← report schema, geometry hash, experiment record
  evaluation/preview.py               ← matplotlib render of tessellation (Agg)
  aero/conditions.py                  ← station Re and AoA sweep (pure)
  aero/coordinates.py                 ← normalized XFOIL .dat writer
  aero/xfoil_lib.py                   ← ctypes bridge to libxfoil.so
  aero/xfoil_adapter.py               ← M2 Evaluator implementation
  aero/validation.py                  ← geometry/symmetry/convergence/reference checks
  cfd/conditions.py                   ← air properties and operating points
  cfd/case.py                         ← OpenFOAM blockMesh/snappyHexMesh/simpleFoam case writer
  cfd/openfoam_adapter.py             ← M2 Evaluator implementation + solver bridge
  cfd/validation.py                   ← mesh/fan-law/convergence/reference checks
  agent/schema.py                     ← proposal contract and guardrails
  agent/context.py                    ← deterministic history from store
  agent/proposer.py                   ← bounded LLM proposal construction
  agent/replay.py                     ← record/replay proposals
  agent/opencode_client.py            ← env-configured OpenCode API client
  campaign/budgets.py                 ← campaign caps and stop rules
  campaign/registry.py                ← valid-only best-candidate registry
  campaign/runner.py                  ← autonomous loop orchestration
  demo/api.py                         ← FastAPI facade for the demo surfaces
  demo/state.py                       ← evidence card from real store records
  demo/run_bridge.py                  ← background geometry-only demo run
  demo/static/                        ← landing page + dashboard + 3D STL viewer
  engine/design_space.py              ← bounds, mutation, derived-field recomputation
  engine/evaluator.py                 ← evaluator protocol + geometry adapter
  engine/store.py                     ← v2 records, index, query, resume, archives
  engine/campaign.py                  ← OFAT enumeration, runner, campaign report
  dashboard/server.py                 ← FastAPI prototype API
  dashboard/static/                   ← minimal UI (HTML/JS)
  configs/design_space_b0.json        ← machine-readable M2 design space
  scripts/check_environment.py
  scripts/generate_baseline.py        ← --dry-run / --force / --output / --experiments
  scripts/validate_baseline.py
  scripts/run_campaign.py             ← --dry-run / --campaign / --resume / --force
  scripts/serve_dashboard.py          ← local dashboard prototype server
  tests/                              ← pure + FreeCAD + FastAPI test modules
  exports/B0/                         ← generated artifacts (fresh; git-ignored)
  experiments/B0/experiment.json      ← fresh B0 record (tracked)
  README.md                           ← module docs (commands and values verified)
```

### Reusable interface (keep it stable)

```python
from cad_autoresearch.cad.generator import generate_baseline

result = generate_baseline(
    config_path, output_dir, experiments_dir,
    archive_existing=False, render=True, hypothesis="...",
)
```

The CAD subsystem is already reusable independently of any agent. The
**evaluator is not yet an interface** — "geometry-only" is baked into
`report.make_experiment_record`. M3+ needs an evaluator contract.

---

## 8. Architecture gaps and risks (for planning)

### Mapping to the target architecture

```
Engineering spec / design space   → only baseline JSON; NO design space/bounds
AI research agent                 → absent (correctly deferred)
Parametric CAD                    → ✅ complete for B0
Engineering evaluation            → ✅ L1 geometry only; L2–L4 absent
Experiment engine                 → ✗ single-record generator only
Experiment memory/history         → ✗ one record; no store/query
Human oversight                   → ✗ decision="baseline"; no approval gate yet
```

### Highest-priority technical concerns

1. **Derived-field recomputation (M2 blocker).** The semantics are decided (D1:
   continuous top-level airfoil parameters authoritative; `designation` and
   `stations` derived), but the mutation/recomputation path is not implemented.
   A parameter change must recompute all dependents, or validation will
   reject/contradict.
2. **NACA discretization — resolved.** Use generalized NACA 4-digit math with
   continuous camber/position/thickness; the designation is a derived label.
3. **No objective.** Geometry-only can validate but not rank aerodynamic
   performance. M2 uses valid/invalid only (D2); do not disguise a proxy as
   performance.
4. **Determinism scope.** The geometry hash is config + generator version only
   (not BRep, not FreeCAD version). Same-input reproducibility is proven;
   cross-version reproducibility is not. M2 must define the hash scope and
   record tool versions.
5. **Pitch/airflow convention — decided.** Pitch is measured from the rotor
   plane (0° tangential, 90° axial); airflow is assumed +Z until M4 validates it.
6. **No structural/manufacturing validation.** 0.66 mm tip sections are not
   proven printable/strong; keep them labeled unvalidated. Review at M7.
7. **Artifact/versioning policy — resolved.** Exports and archived runs are
   ignored; experiment records are tracked; logical commits, no push.

### Architecture decision records (ADRs)

Decided 2026-12-12 (recorded in `tasks/PROJECT_PLAN.md` §4):

- Authoritative config fields: continuous top-level airfoil parameters;
  designation and stations derived (D1).
- NACA parameterization: generalized NACA 4-digit math with continuous
  camber/position/thickness (D1).
- Units and sign conventions: mm/degrees; rotor axis +Z; pitch from rotor plane;
  airflow +Z until validated (D3).
- Artifact retention and git policy: exports/archives ignored; experiment
  records tracked; logical commits, no push (D6).

Still to write with M2/M3/M4 specs:

- Evaluator interface contract (inputs, outputs, provenance, replaceability).
- Determinism definition (what is hashed; which tool versions are pinned).
- Acoustic evaluation scope and method (conditional M4A).

---

## 9. Recommended next steps (priority order)

### Step 0 — Close M1 cleanly ✅ complete (2026-12-12)

- Regenerated B0 with `--force`; previous run archived, not deleted.
- Full FreeCAD suite: 75/75 passed.
- Fixed the README/spec FreeCAD invocation.
- Added `.gitignore`; exports/archives ignored, experiment record tracked.
- Updated M1 spec, plan, and todo with honest status and measured values.
- Committed in `61e1df4`, `0cfb04e`, `cb3b237`, `e691d00`.

### Step 1 — DEFINE M2 ✅ complete (2026-12-12)

- M2 spec approved at `spec/SPEC-cad-autoresearch-M2.md`.
- Design space, mutation, store, evaluator contract, OFAT rule, dashboard
  prototype, and boundaries are specified.

### Step 2 — PLAN ✅ complete (2026-12-12)

- 12 tasks, five slices, checkpoints A/B/D/E, and gate G2 in `tasks/plan.md`.
- M1 checklists archived as `tasks/plan-M1.md` / `tasks/todo-M1.md`.

### Step 3 — BUILD ✅ complete (2026-12-12)

- Nine feature commits from `5382182` through `e037622`.
- Full 15-point campaign: 11 valid, 3 config-invalid, 0 CAD failures.
- FastAPI dashboard prototype with static UI.

### Step 4 — VERIFY / REVIEW ✅ complete (2026-12-12)

- 135 tests passed with FreeCAD + FastAPI (360.7 s); 4 subtests passed.
- B0 regression 45/45 and geometry hash unchanged.
- Rerun idempotency and resume verified.

### Roadmap status

M1–M7 are implemented. The only remaining action is the **human decision** to
approve (or reject) a final design using the M7 approval gate; no further
milestone is planned in this roadmap.

> SHIP is not yet relevant (local research tool). Use
> `git-workflow-and-versioning` + `documentation-and-adrs` to keep history clean.

---

## 10. Decisions (status after the 2026-12-12 planning pass)

Resolved:

1. **Design-space semantics.** Continuous top-level airfoil parameters are
   authoritative; `designation` and `stations` are derived (D1).
2. **M2 decision rule.** Valid/invalid only; no geometric proxy (D2).
3. **Pitch/airflow convention.** Pitch from the rotor plane; airflow +Z until
   M4 validates it (D3, assumption).
4. **M1 close-out.** Authorized and complete (D4).
5. **FreeCAD invocation.** `PYTHONPATH=<env>/lib <env>/bin/python`; `freecadcmd`
   is the generator fallback (D5).
6. **Git policy.** Exports/archives ignored; experiment records tracked; logical
   commits, no push (D6).

Still requiring human input:

7. **Acoustic evaluation placement.** Conditional M4A before M5, or explicit
   deferral (D11). See `tasks/PROJECT_PLAN.md` §5 and §10.
8. **M2 budget/store — resolved.** 15-point OFAT campaign and file-based JSON
   store were implemented and verified (D9/D10).
9. **Aero/CFD environments — resolved.** XFOIL (D12/D13) and OpenFOAM with
   internal fan-law/mesh validation (D14) are implemented and verified.
10. **Agent/campaign/manufacturing policies.** M5 uses the OpenCode API with
    env-only credentials and a fake responder in tests (D15); token cap, endpoint
    and temperature still to confirm. M6 budgets and M7 manufacturing remain open.
11. **Dashboard (D18).** A local prototype is built in M2; the production live
    dashboard is specified in M7, letting the user run experiments and see CAD
    artifacts and the whole experiment process.
12. **Project identity (D19).** `cad_autoresearch` is the **main/root project**;
    the earlier airfoil-noise classifier is a standalone, built-and-tested
    component and a step toward it, preserved and not a geometry evaluator. No
    file moves are approved; the notebook stays at its current path for now.

The full register is in `tasks/PROJECT_PLAN.md` §4.

---

## 11. Hard boundaries for every session

- **Always:** validate JSON before geometry; preserve failures; write artifacts
  atomically; run tests after each slice; report actual FreeCAD status.
- **Ask first:** install/upgrade anything; add notebook dependencies; commit or
  push; overwrite a non-empty export directory; change baseline parameters.
- **Never:** edit the notebook; delete README sections; fabricate results;
  claim optimization/acoustic performance; use the classifier to score geometry;
  promote invalid geometry; collapse milestones.

---

## 12. Fresh-session verification protocol

Run these **before** planning or coding. Expect the state described above; if it
differs, update this file.

```bash
# 1. Git state
git status --short
git log --oneline -3

# 2. Pure tests (no FreeCAD; 13 expected skips)
PYTHONPATH=. python3 -m unittest discover -s cad_autoresearch/tests -p 'test_*.py'

# 3. Pure dry run (no FreeCAD)
python3 cad_autoresearch/scripts/generate_baseline.py --dry-run

# 4. Environment report (needs the FreeCAD lib on PYTHONPATH)
PYTHONPATH=/home/omer/miniconda3/envs/fan-cad/lib \
  /home/omer/miniconda3/envs/fan-cad/bin/python \
  cad_autoresearch/scripts/check_environment.py

# 5. Full suite with FreeCAD + FastAPI + libxfoil + OpenFOAM (236 expected passes, ~8 min)
PYTHONPATH=/home/omer/miniconda3/envs/fan-cad/lib \
  /home/omer/miniconda3/envs/fan-cad/bin/python -m pytest cad_autoresearch/tests -v

# 6. Campaign dry run (pure, no FreeCAD):
python3 cad_autoresearch/scripts/run_campaign.py --dry-run

# 7. Full geometry-only campaign (writes to explicit dirs):
PYTHONPATH=/home/omer/miniconda3/envs/fan-cad/lib \
  /home/omer/miniconda3/envs/fan-cad/bin/python \
  cad_autoresearch/scripts/run_campaign.py --campaign C1

# 8. Local dashboard prototype:
PYTHONPATH=/home/omer/miniconda3/envs/fan-cad/lib \
  /home/omer/miniconda3/envs/fan-cad/bin/python \
  cad_autoresearch/scripts/serve_dashboard.py --port 8765

# 9. Aero dry run (pure, no XFOIL):
python3 cad_autoresearch/scripts/run_aero.py --dry-run

# 10. Real 2D evaluation (isolated fan-aero env):
conda run -n fan-aero python cad_autoresearch/scripts/run_aero.py

# 11. CFD dry run (pure, no solver):
python3 cad_autoresearch/scripts/run_cfd.py --dry-run

# 12. Real CFD case (isolated fan-cfd env):
conda run -n fan-cfd python cad_autoresearch/scripts/run_cfd.py

# 13. Agent proposal dry run (fake responder, no API call):
python3 cad_autoresearch/scripts/propose.py --dry-run

# 14. Autonomous campaign dry run (fakes, no API/solver):
python3 cad_autoresearch/scripts/run_autonomous.py --campaign A2 --dry-run

# 15. Demo frontend (landing + live dashboard with 3D STL viewer):
python3 cad_autoresearch/scripts/serve_demo.py --port 8780
```

### Regenerate B0 safely (already done at close-out; future runs still need approval)

```bash
PYTHONPATH=/home/omer/miniconda3/envs/fan-cad/lib \
  /home/omer/miniconda3/envs/fan-cad/bin/python \
  cad_autoresearch/scripts/generate_baseline.py --force
```

`--force` archives the existing export **and** experiment directories under a
UTC timestamp; nothing is deleted.

### Verify freshness of artifacts

```bash
# Close-out regenerated the artifacts; expect the current key to be present.
grep -R "min_measured_section_thickness_mm" cad_autoresearch/exports/B0/validation.json
# If absent → artifacts are stale → regenerate only with approval.
```

### Environment bootstrap (already done; for reference)

```bash
conda create -y -n fan-cad --override-channels -c conda-forge \
  "freecad=1.1.3" "python=3.11" pytest numpy matplotlib
```

---

## 13. One-paragraph handoff

Milestones 1 through 6 are **complete and cleanly closed**. M1 delivers
deterministic B0 CAD (45/45 checks, FCStd/STEP/STL/JSON/PNG, reproducible hash
`sha256:4b784399…`). M2 adds the deterministic geometry-only experiment engine:
machine-readable design space, config mutation, file-based experiment store with
resume, replaceable evaluator protocol, OFAT campaign runner with preserved
failures, and a local FastAPI dashboard prototype. M3 adds a real XFOIL-backed
2D evaluator in the isolated `fan-aero` env, per-station Reynolds numbers, an AoA
sweep, validation cases, and honest low-Re failure preservation. M4 adds a
full-fan OpenFOAM evaluator in the isolated `fan-cfd` env with steady MRF,
mesh/convergence checks, and internal fan-law validation. M5 adds an OpenCode
API-backed research agent with bounded proposals from experiment history,
guardrails, replay, and a fake responder for all tests — no real API call was
made. M6 adds the autonomous campaign loop with 10-run/4-core-hour/3-strike
budgets, resumable state, preserved failures, and a valid-only best-candidate
registry. M7 adds the final engineering review: baseline-vs-optimized report,
FDM-prototype printability screening, a production dashboard for artifacts and
process state, and an explicit human approval gate. A demo frontend adds a
landing page and a live dashboard with an interactive 3D viewer for the real
generated STL. The full suite passes 236
tests. `cad_autoresearch` is the main/root project, with the earlier classifier
preserved as a standalone component and never used as an evaluator. The roadmap
is complete; the only remaining action is the **human decision** to approve or
reject a final design using the M7 gate.
