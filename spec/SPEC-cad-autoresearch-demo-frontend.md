# Spec: Demo Frontend — Landing + Live Dashboard (V1)

Status: implemented — demo frontend complete 2026-12-13
Date: 2026-12-13
Source intent: confirmed interview (leadership/investor demo)
Code baseline: `cad_autoresearch` at `2ee2e8b`
Approved visual concept: `docs/demo-concept.html` (OpenCode-inspired, 2026-12-13)

## 1. Objective

Build a **demo-first frontend with two surfaces**:

1. A **landing page** that explains the concept in plain language — the
   autonomous experiment loop, why the evaluator is independent, and why results
   are preserved — ending with a clear entry into the live dashboard.
2. A **live dashboard** where the audience sees actual generated CAD in an
   interactive 3D viewer: orbit, pan, zoom, and inspect the artifact they just
   watched being produced. The evidence card remains the proof of rigor —
   geometry hash, evaluator name/version, verdict, and lineage — and one live
   candidate run populates it from the engine.

The first 10 seconds of both surfaces must install the same belief in a
leadership/investor audience: **the engineering rigor is defensible**.

This is a presentation layer. It does not change evaluators, the experiment
engine, or the classifier boundary.

## 2. Assumptions I'm making

Correct these now or approve them with the spec:

1. Zero-build frontend: vanilla HTML/CSS/JS served by FastAPI static files. No
   React/Vite/npm toolchain — the demo must start with one Python command.
2. OpenCode-inspired visual system, approved 2026-12-13 via
   `docs/demo-concept.html`: near-black `#0c0c0c`, surfaces `#161618`/`#1c1c1f`,
   blue `#007aff`/`#4f8bff`, status green `#54d483`, warning `#f4b434`, danger
   `#ed5a5a`; Inter for body and OpenMono for headings, labels, hashes, and the
   footer. Square corners, hairline borders, no gradients. Fonts are embedded
   locally from opencode.ai — offline-safe, no CDN.
3. Curated opening state comes from **real** records in the store, arranged for
   the story; no invented values.
4. The one live action is a **real geometry-only candidate run** (fast, real CAD,
   real validation) triggered through a demo API; no LLM/OpenCode API call and
   no slow CFD during the demo.
5. The landing page explains the concept; the dashboard's evidence card and 3D
   viewer are the primary screens. Process timeline and approval are secondary.
6. The 3D viewer uses the **actual exported binary STL** from the candidate and
   Three.js with OrbitControls, vendored locally (no CDN, no build step). STL is
   used because STEP/FCStd are not browser-native mesh formats; no CAD editing,
   no glTF conversion, and no engine export changes in V1.
7. The viewer lets users orbit, pan, zoom, reset the view, and toggle wireframe;
   it does not modify geometry or claim simulation accuracy.
8. The demo service runs locally on a single port; no auth, cloud, or database.
9. Approval stays `pending` in the demo; the live action is a run, not a human
   design approval.

## 3. Commands

```bash
# Start the demo frontend (curated real state from the store):
python3 cad_autoresearch/scripts/serve_demo.py --port 8780

# Tests (no browser or CAD required):
PYTHONPATH=. python3 -m unittest cad_autoresearch.tests.test_demo_api -v

# Demo operator script (manual, for the presenter):
# 1. open http://127.0.0.1:8780            → landing page explaining the concept
# 2. click "Open live dashboard"           → /dashboard
# 3. orbit / zoom the real CAD STL in the 3D viewer
# 4. click "Run candidate"
# 5. watch states: proposal -> CAD -> evaluator -> recorded
# 6. point at the new evidence card and reload the 3D viewer from its STL
```

`serve_demo.py` must not call the OpenCode API or any CFD solver.

## 4. Project structure

```
cad_autoresearch/
  demo/
    __init__.py
    api.py                # FastAPI app + demo facade endpoints
    state.py              # curated real state from store/registry (pure)
    run_bridge.py         # background bridge to M2 geometry-only runner
    static/
      index.html            # landing page
      dashboard.html        # live dashboard shell
      styles.css            # shared OpenCode-inspired design system
      landing.js
      dashboard.js          # evidence card, run flow, viewer controls
      vendor/               # three.module.js, STLLoader.js, OrbitControls.js
  configs/demo_b0.json
  scripts/serve_demo.py
  tests/
    test_demo_api.py
```

## 5. Data contract

### Evidence card payload

```json
{
  "experiment_id": "C1-001",
  "campaign_id": "C1",
  "parent_experiment": "B0",
  "geometry_hash": "sha256:...",
  "evaluator": {"name": "geometry-only", "version": "0.1.0", "protocol_version": "evaluator-v1"},
  "decision": "valid",
  "status": "completed",
  "metric": {"name": "envelope_clearance_mm", "value": 0.8137, "unit": "mm"},
  "artifacts": {"preview_png": "...", "stl": "...", "step": "...", "validation_json": "..."},
  "parameter_changes": {"airfoil.max_camber": {"from": 0.04, "to": 0.02}}
}
```

All values are read from M2 records. Missing values are rendered as "—", never
filled with placeholders or invented numbers.

### Endpoints

- `GET /api/demo/state` — curated card, lineage chain, campaign summary, approval status.
- `POST /api/demo/run` — start one real geometry-only candidate run in a background thread.
- `GET /api/demo/status` — current run state: `idle | proposing | cad | evaluating | recorded | failed`.
- `GET /api/demo/files/{experiment}/{name}` — serve preview PNG / STEP / STL / validation JSON.
- `GET /` — landing page explaining the concept, with one CTA: **Open live dashboard**.
- `GET /dashboard` — live dashboard (evidence card + 3D viewer + run control).

The 3D viewer loads `/api/demo/files/{experiment}/stl` directly with Three.js
`STLLoader`; no conversion endpoint is required in V1.

## 6. Frontend design

### Landing page (`/`)

- OpenCode-style top bar and left mono nav rail.
- Hero headline: "An engineering system that shows its work." Supporting line in
  plain language: a researcher changes controlled parameters, independent tools
  evaluate the generated CAD, and every attempt is recorded — including failures.
- Four-step loop diagram: propose → generate CAD → evaluate → record, each with
  one sentence and a small monospace index.
- Proof strip: independent evaluator, preserved failures, reproducible hash,
  human-controlled final approval.
- One primary CTA: **Open live dashboard**. No tables, no login.
- Full OpenCode-inspired footer with wordmark, bracketed nav, status bars, theme
  control, and copyright.

### Dashboard first screen (`/dashboard`, 10-second impression)

- Full-viewport dark canvas with the same nav rail and top bar.
- Left: **interactive 3D viewer** showing the real candidate STL, with
  orbit/pan/zoom, reset view, and wireframe toggle. The user can grab the generated
  CAD artifact and play with it immediately.
- Right: one large evidence card:
  - top row: `C1-001` + green `VALID` badge + `B0 → C1-001` lineage;
  - geometry hash (monospace, shortened), evaluator name/version,
    measured value with unit, and one changed parameter;
  - footer: "Independent evaluator · Failures preserved · Reproducible hash".
- Below the fold: process trail, approval status, and artifact downloads.
- One primary button near the card: **Run candidate**. No tables above the fold.

### Live run interaction

- Clicking **Run candidate** starts a real geometry-only candidate via the M2 runner.
- Status chips animate through `proposing → CAD → evaluator → recorded`.
- On completion, the card updates with the new real record: hash, verdict,
  artifact links, and lineage. The 3D viewer reloads that candidate's actual STL
  so the audience can grab and inspect the artifact they just watched produced.
  A subtle flash confirms the transition.
- Failures are shown in place with a reason; the card does not disappear.

### Secondary panels (below the fold)

- Compact campaign timeline: experiment IDs, decisions, preserved failures.
- Approval status: `pending` by default; no approve button in V1.
- Downloads: STEP / STL / FCStd / validation JSON links.

### Visual system

- Palette: background `#0c0c0c`, surface `#161618`, elevated `#1c1c1f`,
  border `#38383a`, text `#fafafa`, secondary `#c7c7cc`, muted `#8f8f94`.
- Accent `#007aff` / dark-theme `#4f8bff`; valid `#54d483`; warning `#f4b434`;
  danger `#ed5a5a`.
- Type: Inter for body; OpenMono for headings, labels, hashes, nav indexes, and
  footer. Headings are regular weight with tight letter-spacing, not bold.
- Square corners (border-radius 0), 1px hairline borders, no shadows or
  decorative gradients. One bright element: the evidence card verdict/hash.
- Layout: left mono nav rail with `[01]`-style indexes; main content anchored
  left; full-width footer with wordmark, bracketed nav columns, status bars,
  theme control, and `© 2026 CAD-autoresearch`.
- 8px spacing scale; 12–15px base type; 1440×900 target, responsive to 1280 and
  mobile (rail collapses).

## 7. Code style

Python: snake_case, frozen dataclasses for state, stdlib-only pure modules,
atomic JSON where writes occur. Frontend: vanilla ES modules, no framework,
no external CDN assets, small functions, clear DOM IDs, no inline styles beyond
dynamic state classes.

## 8. Testing strategy

- **State tests:** card payload built from real record fixtures; missing values marked.
- **API tests:** `/api/demo/state`, `/api/demo/status`, file endpoint with TestClient.
- **Run bridge tests:** fake runner; status transitions; failure preserved; no CAD in tests.
- **Manual demo checklist:** landing page, dashboard render, STL viewer orbit/zoom,
  Run candidate flow, viewer reload, artifact links.
- **Viewer verification:** confirm the loaded mesh is the candidate's real STL
  (vertex/triangle count from the file), not a placeholder. WebGL interaction is
  a manual browser check; no browser automation or GPU dependency in CI.

## 9. Boundaries

**Always:** use real store values; label missing data; preserve failures; serve
local only; run tests after each slice.

**Ask first:** live API calls, CFD during demo, adding npm/framework dependencies,
changing evaluators or engine logic, pushing to remote.

**Never:** fabricate metrics or hashes; call the classifier; auto-approve a design;
add auth/cloud; change baseline geometry; hide failed experiments.

## 10. Success criteria

1. Landing page explains the concept with one CTA into the dashboard.
2. Dashboard shows the evidence card and an interactive 3D viewer within 10 seconds.
3. The 3D viewer loads the candidate's real STL and supports orbit, pan, zoom,
   reset, and wireframe without loading a placeholder mesh.
4. Card contains geometry hash, evaluator, verdict, and lineage from real records.
5. "Run candidate" triggers a real geometry-only run, updates the card, and
   reloads the viewer with the new candidate's actual STL.
6. Status transitions are visible and honest; failures show reasons.
7. OpenCode-inspired visual system with full footer; no tables above the fold.
8. No OpenCode API call, CFD run, classifier use, or fabricated value.
9. Tests pass; demo service starts with one command.
10. Approval remains `pending`; no auto-promotion.

## Implementation outcome (2026-12-13)

| Result | Evidence |
|---|---|
| Full suite | 236 passed, 1 skipped, 10 subtests (494.9 s) |
| Landing page | concept explanation, 4-step loop, proof strip, CTA, full OpenCode-style footer |
| Dashboard | evidence card + real STL 3D viewer with orbit/pan/zoom/reset/wireframe |
| Live run | real geometry-only candidate; card and viewer reload from the new record |
| Viewer source | Three.js r180 vendored locally with `three.core.js`; official `STLLoader`/`OrbitControls` patterns |
| Bugs found | store query only searched two levels; missing `three.core.js`; both fixed |

The demo is served with `cad_autoresearch/scripts/serve_demo.py` on one local
port. No OpenCode API call, CFD run, classifier use, or fabricated value occurred
during verification.

## 11. Out of scope (deferred)

- React/Vite rewrite or npm toolchain.
- STEP/FCstd parsing in the browser; CAD editing; glTF conversion; engine export changes.
- CFD or XFOIL live during the demo.
- Authentication, cloud deployment, multi-user state.
- Production approval UI or final CAD export in the demo.
- Engine/evaluator changes.

## 12. Open questions

1. Confirm zero-build vanilla frontend with locally vendored Three.js (recommended: yes).
2. Confirm the live action uses geometry-only evaluation (recommended: yes, fast and real).
3. Confirm viewer controls: orbit/pan/zoom/reset/wireframe only (recommended: yes).
4. Should the demo backend start from `experiments/C1` real campaign data, or a
   dedicated curated fixture directory (recommended: real `experiments/C1`)?
