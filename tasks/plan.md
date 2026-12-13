# Implementation Plan: Demo Frontend — Landing + Live Dashboard

Source spec: `spec/SPEC-cad-autoresearch-demo-frontend.md` (approved 2026-12-13)
Visual concept: `docs/demo-concept.html` (approved)
Archived plans: `plan-M1.md` … `plan-M7.md`
Status: implemented — demo frontend complete 2026-12-13

## Overview

Build a zero-build, OpenCode-styled demo frontend: a landing page explaining the
concept and a live dashboard with an evidence card and an interactive 3D viewer
loaded from the candidate's real STL. One live geometry-only run updates both the
card and the viewer.

## Architecture decisions

- Vanilla HTML/CSS/JS + FastAPI static files; no npm/build step.
- Inter/OpenMono and Three.js modules vendored locally; no CDN at runtime.
- Data is read from M2 store via a demo facade API; no fabricated values.
- Live run uses M2 geometry-only runner in a background thread.
- Three.js STLLoader + OrbitControls for orbit/pan/zoom/reset/wireframe.

## Dependency graph

```
state/config (Task 1) ──► API (Task 2) ──► run bridge (Task 3)
                                   │
                                   ▼
                    landing (Task 4) ──► dashboard + 3D viewer (Task 5)
                                   │
                                   ▼
                    verify/docs/push (Task 6)
```

## Task list

**Task 1: Demo state and config** (S)
- Acceptance: evidence payload from real records; missing values marked; deterministic.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_demo_state -v`
- Files: `demo/state.py`, `configs/demo_b0.json`, tests.

**Task 2: Demo FastAPI facade** (S, depends on 1)
- Acceptance: `/api/demo/state`, `/status`, `/files/...`; no fake metrics.
- Verify: `python3 -m unittest cad_autoresearch.tests.test_demo_api -v`
- Files: `demo/api.py`, tests.

**Task 3: Run bridge** (S, depends on 1–2)
- Acceptance: background real geometry-only run; status transitions; failure preserved.
- Verify: fake-runner tests.
- Files: `demo/run_bridge.py`, tests.

### Checkpoint A
- Pure tests pass; no browser/CAD/API calls.

**Task 4: Landing page** (S, depends on 2)
- Acceptance: concept explanation, 4-step loop, proof strip, CTA, OpenCode footer.
- Verify: static file smoke + manual browser review.
- Files: `demo/static/index.html`, `styles.css`, `landing.js`.

**Task 5: Dashboard + 3D viewer** (M, depends on 2–4)
- Acceptance: evidence card, live run flow, real STL loaded in Three.js viewer with orbit/pan/zoom/reset/wireframe; viewer reload on new record.
- Verify: dashboard tests + manual browser review.
- Files: `demo/static/dashboard.html`, `dashboard.js`, `demo/static/vendor/`, scripts.

**Task 6: Verify, docs, push** (S)
- Acceptance: full suite green; demo service starts with one command; docs updated.
- Verify: pytest, git status.

## Checkpoints
- A after Task 3.
- Demo-ready after Task 5.

## Risks
| Risk | Mitigation |
|---|---|
| Three.js bare imports fail offline | vendor modules + import map; no CDN. |
| STL viewer heavy | binary STL from existing exports; no conversion; cap pixel ratio. |
| Demo run slow | geometry-only evaluator; no CFD/API. |
| Fabricated evidence | read from store only; mark missing as "—". |
