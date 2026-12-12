# Project Plan: Autonomous Fan Engineering Research System

Status: draft for human review
Date: 2026-12-12
Sources: `PROJECT_MASTER.md`, `spec/SPEC-fan-autoresearch-M1.md`
Scope: M1 close-out through M7, including cross-cutting architecture and decision gates

This is the project-level plan. It deliberately stops at milestone-level
deliverables and exit gates. Each milestone gets its own spec and task breakdown
at its own DEFINE → PLAN step; planning M3–M7 in implementation detail now would
invent requirements that do not exist yet.

---

## 1. Product definition

The product is the **experiment loop**, not a CAD generator or a chatbot:

```
AI proposes → CAD generator creates → engineering tools evaluate
→ experiment engine judges → results recorded → AI learns → repeat
→ human approves the final design
```

Success means an inspectable research record: every candidate has a
configuration, a hypothesis, an evaluation with provenance, a decision, and a
lineage. Failures are preserved. The evaluator is independent of the proposer.
The LLM is a replaceable component, not the source of truth.

**Project identity:** the main/root project is `fan_autoresearch`. The earlier
airfoil-noise classifier was a standalone, built-and-tested component — a step
toward this full system — and is preserved, not a geometry evaluator (D19).

**Non-goals:** prompt-to-CAD, black-box optimization, a surrogate trained on the
existing classifier, or any claim that geometry validity equals performance.

---

## 2. Starting point (verified 2026-12-12)

M1 is closed. The starting state is:

| Item | State |
|---|---|
| B0 generation | Works; 45/45 validation checks pass |
| Full test suite | 75/75 pass with FreeCAD (160.5 s) |
| Pure test suite | 75 ran, 62 executed, 13 FreeCAD tests skipped |
| Geometry hash | `sha256:4b784399588b6537fb9993bc71a623c5ac99bed1cc5824b0b83816786aa3b264` |
| Envelope clearance | 0.8137 mm actual vs 1.0 mm nominal at the tip station |
| Min measured thickness | 0.6592 mm |
| Artifacts | FCStd, STEP (combined/rotor/housing), STL, validation.json, experiment.json, preview.png |
| Artifact freshness | Regenerated with `--force`; previous run archived, not deleted |
| Git hygiene | `.gitignore` excludes regenerable exports and archived runs |
| Docs | M1 spec, plan, and todo reflect verified status |

What does **not** exist yet:

- a machine-readable design space with bounds;
- config mutation with dependent-field recomputation;
- an experiment store, query, or resume capability;
- a campaign runner;
- an evaluator interface independent of geometry-only reporting;
- any aerodynamic, CFD, or acoustic evaluation;
- any LLM research agent;
- any automated best-candidate maintenance or stopping rules.

---

## 3. Planning principles

1. **One milestone at a time.** Each milestone must pass its exit gate before the
   next begins. No collapsing M2–M7 into one build.
2. **Evaluator independence.** The proposer (human, script, or LLM) never grades
   its own candidate. Evaluation is a separate, replaceable module with recorded
   inputs, settings, tool versions, and outputs.
3. **Honest evidence.** Measured, estimated, assumed, and illustrative values are
   labeled and never mixed. Geometry validity is not performance. 2D airfoil
   analysis is not full-fan performance. The classifier is never an evaluator.
4. **Preserve failures.** Rejected candidates remain in history with their
   configuration and failure reason. The baseline is never overwritten.
5. **Reproducibility.** Same configuration + same code + same evaluator version
   produces the same record and the same geometry hash. Deviations are recorded,
   not hidden.
6. **Human control.** Promotion of a final design, installation of new
   evaluation tools, compute budgets, and changes to engineering constraints
   require human approval.
7. **Thin vertical slices.** Each build slice leaves the system runnable and
   testable: model + store + runner + report, not "all models, then all stores."

---

## 4. Decision register

Resolved decisions from the 2026-12-12 planning pass:

| ID | Decision | Status | Rationale |
|---|---|---|---|
| D1 | Airfoil shape is parameterized continuously: `max_camber`, `camber_position`, `max_thickness` are authoritative; the NACA designation is a derived label; radial stations are derived from root/tip values and station count. | **Decided** | Keeps the stated continuous design space representable; avoids redundant fields drifting. |
| D2 | The M2 geometry-only decision rule is **valid/invalid only**. No performance ranking or geometric proxy ordering. | **Decided** | Geometry cannot rank aerodynamics; "best" waits for M3. |
| D3 | Pitch remains measured from the rotor plane (0° = tangential, 90° = axial). Airflow is assumed along **+Z** until M4 validates it. | **Decided (assumption)** | Preserves M1 convention; pins the sign for future aero/CFD work. |
| D4 | M1 close-out is authorized and complete. | **Decided** | Unblocks M2. |
| D5 | Canonical FreeCAD invocation is the environment's `python` with `PYTHONPATH=<env>/lib`; `freecadcmd` is a documented generator fallback. | **Decided** | Verified on this machine; `conda run -n fan-cad python` cannot import FreeCAD. |
| D6 | Git policy: ignore regenerable exports and archived runs; track the small experiment records; commit in logical chunks; no push. | **Decided** | Keeps history reviewable and artifacts reproducible. |
| D18 | A **dashboard prototype** that can **run experiments** and show CAD artifacts/process state is built in **M2**; the production live dashboard is specified and delivered in the **M7 spec**. The M2 runner/store stay callable as a clean API so M7 can build on them. | **Decided (2026-12-12)** | User wants early hands-on access; full production dashboard stays at final stage. |
| D19 | `fan_autoresearch` is the **main/root project**. The earlier airfoil-noise classifier is a standalone, built-and-tested component and a step toward this system — preserved, and not a geometry evaluator. No file moves are approved; notebook stays at its current path. | **Decided (2026-12-12)** | User direction: head toward the full fan system, not rename it after the classifier. |

Decisions intentionally deferred to milestone specs:

| ID | Decision | Owner milestone | Notes |
|---|---|---|---|
| D7 | Evaluator interface contract: inputs, outputs, provenance, failure semantics, replaceability. | M2 spec | Geometry evaluator is the first implementation; M3/M4 must conform. |
| D8 | Determinism definition: what is hashed, which tool versions are pinned, cross-version policy. | M2 spec | M1 hashes config + generator version, not BRep or FreeCAD version. |
| D9 | Experiment store schema, index, lineage, retention, and resume semantics. | M2 spec | Recommend file-based JSON + index for M2; revisit at M6 scale. |
| D10 | M2 campaign budget and design. | M2 spec | Proposal: baseline + 7 parameters × low/high = 15 experiments (OFAT). |
| D11 | Acoustic evaluation placement. | Project gate after M4 | The evaluation ladder lists acoustics, but no milestone owns it. See §5. |
| D12 | Aero/CFD environment routes and install approvals. | M3/M4 specs | XFOIL and OpenFOAM are not installed; both require human approval. |
| D13 | M3 operating conditions: Re range, angle range, station treatment. | M3 spec | Must be documented before trusting metrics. |
| D14 | M4 validation reference and compute budget. | M4 spec | Manufacturer/published fan curve if available; otherwise state the limitation. |
| D15 | M5 model/provider, prompting, cost, and replay policy. | M5 spec | Agent must be auditable and replaceable. |
| D16 | M6 stopping rules and core-hour budget. | M6 spec | Must be approved before an unattended campaign. |
| D17 | M7 manufacturing assumptions. | M7 spec | FDM prototype vs injection molding changes the structural review. |

---

## 5. Milestone plan

### Milestone status board

| Milestone | Outcome | Status | Gate |
|---|---|---|---|
| M0/M1 | Baseline CAD foundation and clean close-out | **Complete** | G0 |
| M2 | Deterministic geometry-only experiment engine | Not started | G1, G2 |
| M3 | 2D airfoil aerodynamic evaluation | Not started | G3 |
| M4 | Full-fan CFD evaluation | Not started | G4 |
| M4A (conditional) | Acoustic evaluation | Not started; scope decision pending | G4A |
| M5 | Intelligent research agent | Not started | G5 |
| M6 | Autonomous optimization campaigns | Not started | G6 |
| M7 | Final engineering review and human approval | Not started | G7 |

### M0 — M1 close-out (complete)

**Outcome:** fresh B0 artifacts, honest docs, ignore policy, verified test suite.

**Exit evidence (G0):**

- 45/45 B0 validation checks pass.
- 75/75 tests pass with FreeCAD; 13 tests skip cleanly without it.
- Artifacts contain the current keys and match code; geometry hash reproduces.
- M1 spec, plan, and todo reflect actual status and measured values.
- `.gitignore` prevents regenerable artifacts from entering history.
- M1 work is committed in logical, reviewable commits.

### M2 — Deterministic experiment engine

**Objective:** run repeatable geometry-only campaigns with complete records,
lineage, and a valid/invalid decision. No LLM, CFD, or acoustics.

**Entry criteria:** G0 passed; D1/D2 decisions accepted; M2 spec approved.

**Deliverables:**

1. **Design-space model** — machine-readable JSON with the seven adjustable
   parameters, bounds, fixed parameters, and derived-field rules.
2. **Config mutation** — authoritative top-level parameters; deterministic
   recomputation of designation, stations, thickness limits, and dependent
   geometry checks. Invalid mutations fail before CAD.
3. **Evaluator interface** — a geometry evaluator adapter that returns validity,
   measured values, checks, provenance, and failure reasons. It must be
   replaceable by future aero/CFD evaluators without changing the experiment
   engine.
4. **Experiment store** — schema, stable IDs, parent lineage, parameter
   snapshots, evaluator settings, artifacts, decisions, and query/index.
5. **Campaign runner** — OFAT strategy, resumable execution, deterministic
   ordering, failure preservation, and a campaign report.
6. **Decision rule** — valid if all geometry checks pass; invalid otherwise.
   Every valid candidate is retained; no candidate is called "best."
7. **Dashboard prototype** — a minimal local UI that launches campaigns through
   the runner API, shows progress/decisions/failures, and displays CAD artifacts
   (preview PNG, validation.json, experiment records). Prototype only; the
   production dashboard stays in M7. No new dependency without approval.

**Exit criteria (G2):**

- A campaign of at least 10 experiments completes from a clean store.
- Invalid candidates are preserved with failure reasons; no invalid geometry is
  promoted.
- Re-running the same campaign yields identical decisions and geometry hashes.
- An interrupted campaign resumes without duplicating or losing records.
- The dashboard prototype can launch a campaign and display artifacts and
  process state through the headless runner/store API.
- The report separates measured values from assumptions and says explicitly that
  no aerodynamic ranking was performed.
- No LLM, CFD, acoustic, database, or production-dashboard dependency was
  added; the M2 dashboard is a local prototype only.
- Pure tests pass without FreeCAD; integration tests pass or skip honestly.

**Rough effort:** 6–9 focused sessions (includes the dashboard prototype).
**Primary risks:** derived-field drift, store schema churn, OFAT's inability to
detect interactions, the temptation to call a geometric margin "performance,"
and dashboard scope growing beyond a prototype.

**OFAT proposal for the M2 spec:** baseline plus two levels for each of the seven
parameters = 15 experiments. This is a screening campaign, not optimization.
The report must state that OFAT cannot detect parameter interactions and that
the design space is sampled, not searched.

### M3 — 2D airfoil aerodynamic evaluation

**Objective:** real 2D airfoil lift/drag analysis at documented operating
conditions, with validation and uncertainty. This is **not** full-fan
performance.

**Entry criteria:** G2 passed; aero environment approved (D12); evaluator
contract stable (D7).

**Deliverables:**

1. XFOIL-class adapter implementing the evaluator contract.
2. Documented operating conditions: Reynolds number range per station, angle
   range, Mach assumption, transition/turbulence settings, and convergence
   limits.
3. Validation cases against published NACA data or a trusted reference, with
   stated tolerances.
4. Metrics: lift coefficient, drag coefficient, and their ratio where defined;
   convergence flags and failure reasons.
5. Station-level results and a clearly labeled aggregation policy — or an
   explicit refusal to aggregate into a fan-level score.

**Exit criteria (G3):**

- Reference cases reproduce within a stated tolerance or the discrepancy is
  explained.
- Every run records tool version, settings, convergence status, and outputs.
- Results are labeled 2D and section-level; no full-fan claim is made.
- Failures and unconverged runs are preserved, not silently dropped.

**Rough effort:** 4–6 focused sessions.
**Primary risks:** XFOIL robustness at low Re and high angle, coordinate quality,
single-tool overtrust, and aggregating station results into a misleading score.

### M4 — Full-fan CFD evaluation

**Objective:** rotor simulation producing flow rate, pressure rise, torque,
power, and efficiency with convergence and validation evidence.

**Entry criteria:** G3 passed; CFD environment approved (D12); a validated
geometry export path; defined operating point and boundary conditions.

**Deliverables:**

1. OpenFOAM-class case template, versioned.
2. Rotating-zone strategy decision (MRF vs sliding mesh) with rationale.
3. Mesh independence study and convergence criteria.
4. Metric extraction into the evaluator contract: flow rate, pressure rise,
   torque, power, efficiency, and solver health.
5. Validation against published/manufacturer data where available, or a
   documented cross-check against fan laws and grid convergence.
6. Runtime and compute budget per candidate.

**Exit criteria (G4):**

- Mesh-independent results within the stated tolerance.
- Convergence criteria are explicit and met, or the run is recorded as failed.
- Results are compared with a reference or the absence of a reference is stated
  as a limitation.
- Runtime per candidate is known well enough to set an M6 budget.
- No acoustic claim is made from aerodynamic CFD alone.

**Rough effort:** 8–12 focused sessions (highest-risk milestone).
**Primary risks:** CAD cleanliness for meshing, rotating-zone setup, turbulence
model choice, compute cost, and scarcity of trustworthy validation data.

### M4A (conditional) — Acoustic evaluation

**Objective:** aeroacoustic simulation or physical measurement of the fan noise,
never the existing classifier.

**Why this is flagged:** the evaluation ladder lists acoustic evaluation as
level 4, but the M1–M7 roadmap has no milestone that owns it. For a project
named around self-noise, an aerodynamic-only optimization loop can improve the
wrong objective. The project should decide explicitly whether acoustics is in
scope before M5/M6, not discover the gap at final review.

**Entry criteria:** G4 passed; a feasibility decision on method and budget.

**Deliverables:**

- method selection memo (CAA/URANS, hybrid, or physical measurement);
- setup or measurement plan with metrics (e.g., SPL, tonal/broadband split);
- uncertainty and limitations;
- integration with the evaluator contract, or an explicit deferral record.

**Exit criteria (G4A):**

- A validated method exists and is documented, **or**
- the project explicitly defers acoustics with the reason and consequences
  recorded.

**Rough effort:** 6–12 focused sessions if simulation; a measurement campaign is
separately budgeted.
**Primary risks:** high cost and low maturity, no validated baseline, and the
temptation to substitute the classifier's predictions for acoustic evidence.

### M5 — Intelligent research agent

**Objective:** an LLM proposes hypotheses and bounded parameter changes using
experiment history, with auditable evidence and no authority over evaluation.

**Entry criteria:** G2 plus at least one validated evaluator (G3 or G4); agent
contract defined.

**Deliverables:**

1. Proposal schema: candidate parameters, hypothesis, expected effect, evidence
   references, confidence, and decision rule.
2. Context builder from experiment history (successes, failures, measurements,
   lineage).
3. Guardrails: bounds enforcement, no fabricated results, no baseline
   overwrite, no promotion without an evaluator verdict.
4. Logging: model, version, prompt, parameters, and outputs for replay.
5. Offline replay mode using recorded history.

**Exit criteria (G5):**

- Proposals are schema-valid, within bounds, and cite prior experiments.
- Replaying a recorded campaign reproduces the same proposals given the same
  model/settings, or differences are documented.
- The evaluator remains authoritative; the agent cannot mark its own candidate
  valid.
- A human can audit every proposal and decision.

**Rough effort:** 4–6 focused sessions.
**Primary risks:** hallucinated rationale, overfitting to a tiny history,
non-determinism, cost, and prompt injection from untrusted experiment content.

### M6 — Autonomous optimization campaigns

**Objective:** run the full loop with budgets, stopping rules, failure recovery,
and best-candidate maintenance.

**Entry criteria:** G5 passed; stable evaluator(s); approved compute budget and
stopping rules (D16).

**Deliverables:**

1. Campaign orchestrator with deterministic scheduling and budget accounting.
2. Stopping rules: experiment count, core-hour cap, convergence, or marginal
   improvement — defined before the campaign.
3. Failure/retry policy that preserves every attempt and never hides a failure.
4. Best-candidate registry with lineage and reproducibility instructions.
5. Campaign report: what was tried, what was learned, what was rejected, and
   what remains uncertain.

**Exit criteria (G6):**

- A campaign completes unattended within the approved budget.
- Every attempt is recorded; failures are preserved.
- The best candidate is reproducible from its record.
- Promotion remains a human decision.
- The report separates measured performance from estimates and assumptions.

**Rough effort:** 4–6 focused sessions.
**Primary risks:** runaway compute cost, evaluator flakiness, silent degradation,
and insufficient exploration masquerading as convergence.

### M7 — Final engineering review

**Objective:** baseline-vs-optimized report, final CAD, structural/manufacturing
review, and human approval.

**Entry criteria:** G6 passed; a candidate selected for review.

**Deliverables:**

1. Comparison report with measured values, uncertainty, and limitations.
2. Final CAD exports and configuration record.
3. Structural and manufacturing assessment under the approved process
   assumptions (D17), or explicit unresolved gaps.
4. Risk register and sign-off record.
5. **Live dashboard** — specified and delivered in the M7 spec, building on the
   M2 prototype: a user-visible view of the CAD artifacts and the whole
   experiment process, with the ability to **run experiments through it** by
   calling the headless runner/store API built in M2 (D18).

**Exit criteria (G7):**

- A human approves the final design.
- No critical issue is unresolved or hidden.
- Every claim is supported by recorded evidence or labeled as an assumption.
- The final CAD is reproducible from its experiment record.

**Rough effort:** 2–3 focused sessions.
**Primary risks:** manufacturing feasibility, unmodeled physics, and overclaiming.

---

## 6. Cross-cutting workstreams

These are not separate milestones; they must be true at every gate.

| Workstream | What must be true | First enforced |
|---|---|---|
| Configuration and design space | Authoritative fields, derived fields, bounds, and fixed parameters are machine-readable; mutation is validated before CAD. | M2 |
| Experiment memory | Every experiment is stored with ID, parent, parameters, evaluator settings, artifacts, decision, and failure reason; query and resume work. | M2 |
| Evaluator contract | Inputs, outputs, provenance, failure semantics, and replaceability are defined once and reused by geometry, aero, CFD, and acoustic evaluators. | M2 |
| Determinism | Canonical config serialization, stable IDs, recorded tool versions, and a documented hash scope. | M2 |
| Units and conventions | Millimetres, degrees in JSON, radians internally, rotor axis +Z, pitch from the rotor plane, airflow +Z until validated. | M2 |
| Artifact and git policy | Exports are regenerable and ignored; experiment records are tracked; archived runs are never deleted silently. | M2 |
| Human oversight | Gates require human approval; no automatic promotion; constraint changes are explicit. | Every gate |
| Documentation and ADRs | Specs, ADRs, and task lists reflect actual state; no stale checkboxes or obsolete commands. | Every gate |
| Compute environments | FreeCAD, XFOIL, and OpenFOAM run in isolated, documented environments; installs require approval. | M3/M4 |
| Testing | Pure tests run without CAD/CFD; integration tests skip honestly; regression cases cover determinism and known failures. | Every slice |
| Observability | Campaign logs, evaluator outputs, and failure reasons are sufficient to reconstruct what happened. | M5/M6 |

---

## 7. Dependency graph

```
M1 close-out (G0)
    │
    ▼
M2 spec (G1) ──► M2 build ──► M2 campaign (G2)
                                  │
                                  ▼
                          M3 aero evaluation (G3)
                                  │
                                  ▼
                          M4 full-fan CFD (G4)
                                  │
                    ┌─────────────┴─────────────┐
                    ▼                           ▼
          M4A acoustics (G4A, conditional)   (skip/defer)
                    │                           │
                    └─────────────┬─────────────┘
                                  ▼
                          M5 research agent (G5)
                                  │
                                  ▼
                     M6 autonomous campaigns (G6)
                                  │
                                  ▼
                     M7 final review + approval (G7)
```

Cross-cutting dependencies:

- The evaluator contract (D7) must be stable before M3, or M3 will fork its own
  reporting logic.
- The experiment store (D9) must be stable before M5, or the agent context will
  be built on a moving schema.
- M4 runtime data must exist before M6 can set a credible core-hour budget.
- M4A's scope decision must happen before M5 optimizes toward a metric that may
  exclude noise.

---

## 8. Effort and budget (rough order of magnitude)

| Milestone | Focused sessions | Main cost driver |
|---|---:|---|
| M1 close-out | Complete | — |
| M2 | 4–6 | Store/schema design, derived-field recomputation, campaign runs |
| M3 | 4–6 | XFOIL integration and validation cases |
| M4 | 8–12 | Meshing, solver setup, mesh independence, validation |
| M4A (conditional) | 6–12 | Acoustic method maturity; measurement is separate |
| M5 | 4–6 | Agent contract, guardrails, replay |
| M6 | 4–6 | Orchestration, budgets, failure recovery |
| M7 | 2–3 | Review, final CAD, sign-off |
| **Total (without M4A)** | **26–39** | |

These are planning ranges, not commitments. Recalibrate after M2 and M3, when
actual CAD/evaluator runtimes are known.

**Compute budget:** not yet established. XFOIL-class runs are cheap; full-fan CFD
can be hours per candidate; acoustic work can be much more expensive. M6 must
not start without an approved core-hour cap.

---

## 9. Risks and mitigations

| Risk | Impact | Likelihood | Mitigation | Trigger |
|---|---|---|---|---|
| CFD cost or validity makes M4 impractical | High | Medium | Start with a coarse case and mesh independence; set a runtime cap; fall back to a documented lower-fidelity path with explicit limits. | M4 case exceeds the budget or fails validation. |
| XFOIL is unreliable at low Re / high angle | Medium | High | Record convergence flags; validate against references; treat unconverged runs as failures, not data. | More than a small fraction of runs fail to converge. |
| Acoustic evaluation is unowned or infeasible | High | High | Conditional M4A gate before M5; explicit deferral with consequences. | No validated method or budget at G4A. |
| LLM proposes plausible but unsupported changes | High | Medium | Schema bounds, evidence requirements, evaluator authority, replay, human audit. | Proposal cites no experiment or exceeds bounds. |
| Derived config fields drift from authoritative values | High | Medium | Single mutation path; recompute dependents; reject inconsistent configs; golden tests. | A config validates but contradicts its own derived values. |
| Experiment store schema churns | Medium | Medium | Freeze the M2 schema; additive migrations only; version the record. | M3/M4 needs a breaking change. |
| Reproducibility drift across tool versions | Medium | Medium | Record tool versions; pin environments; document hash scope; keep archived artifacts. | Same config produces a different hash on another machine. |
| FreeCAD/XFOIL/OpenFOAM environment fragility | Medium | High | Isolated envs; environment check scripts; documented invocations; CI-style smoke tests. | A documented command fails on a clean shell. |
| Small campaign overfits or misleads | Medium | High | State OFAT limits; preserve failures; no "best" claim before M3; expand design space only with evidence. | Report implies a global optimum from 15 experiments. |
| Dashboard prototype grows into a full product in M2 | Medium | Medium | Prototype boundary: local UI over the headless API, no DB/auth/deployment; production dashboard stays in M7; approve any new dependency. | UI work becomes a second subsystem in M2. |
| Scope creep into manufacturing/CAD detail | Medium | Medium | Keep M1 housing simplified; defer fillets/mounting to M7; label all unvalidated features. | A milestone adds cosmetic CAD work. |
| Human gate becomes the bottleneck | Low | Medium | Batch gate reviews; provide evidence packs; keep decisions explicit in the register. | A milestone waits on an unanswered decision. |

---

## 10. Open decisions requiring human input

Blocking the next step (M2 spec):

1. **Approve this project plan.** No M2 spec or code until approved.
2. **M2 experiment budget and OFAT design.** Recommended: baseline + 7
   parameters × low/high = 15 experiments.
3. **Experiment store format.** Recommended: file-based JSON records plus an
   index for M2; revisit only if M6 scale demands it.

Later gates:

4. **Acoustic evaluation placement (D11).** Recommended: conditional M4A gate
   before M5, with an explicit deferral path.
5. **Aero/CFD environment routes (D12).** XFOIL and OpenFOAM installation
   require approval; container vs conda vs system package.
6. **M3 operating conditions (D13).** Reynolds range, angle range, and whether
   station results may be aggregated.
7. **M4 validation reference (D14).** Published fan curve, manufacturer data, or
   a documented cross-check only.
8. **M5 model/provider and cost policy (D15).**
9. **M6 compute budget and stopping rules (D16).**
10. **M7 manufacturing assumptions (D17).**

---

## 11. Immediate next actions

1. **Human review of this plan.** Resolve the three blocking decisions above.
2. **Write `spec/SPEC-fan-autoresearch-M2.md`** covering:
   - the machine-readable design space (7 parameters, bounds, fixed parameters);
   - authoritative-vs-derived field rules and config mutation;
   - experiment store schema, lineage, query, and resume;
   - evaluator interface contract and geometry adapter;
   - OFAT strategy and experiment budget;
   - valid/invalid decision rule and report contents;
   - determinism and idempotency requirements;
   - explicit boundaries: no LLM, CFD, acoustics, database, or production
     dashboard; a local dashboard prototype is in scope.
3. **Write the M2 task breakdown** (`tasks/plan.md` or a milestone-specific plan)
   with acceptance criteria, verification commands, and checkpoints.
4. **Build M2 in vertical slices:** design-space + mutation; store + resume;
   campaign runner + geometry evaluator; 10–20 experiment campaign + report.
5. **Gate review (G2)** before any M3 work.

No implementation starts until the M2 spec is approved.

---

## 12. What this plan deliberately does not do

- It does not prescribe M3–M7 implementation tasks before their specs exist.
- It does not promise aerodynamic, acoustic, or efficiency improvements.
- It does not use the classifier as an evaluator.
- It does not introduce LLM, CFD, acoustic, database, or production-dashboard
  dependencies into M2; it does include a local dashboard prototype.
- It does not modify the notebook or the original README beyond the appended
  pointer.
- It does not authorize installs, commits, pushes, or baseline changes by itself.

---

## 13. Plan maintenance

- Update this file at every gate with actual vs estimated effort and new risks.
- Keep `PROJECT_MASTER.md` as the session-independent handoff; this plan is the
  project-level roadmap, not a replacement for the handoff.
- Record resolved decisions in the decision register with date and rationale.
- If a milestone's scope changes, update its spec first, then this plan.
