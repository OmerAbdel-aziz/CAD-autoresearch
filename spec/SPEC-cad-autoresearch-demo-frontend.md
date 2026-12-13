# Spec: Demo Frontend — CAD-autoresearch (V1)

Status: proposed — awaiting human approval
Date: 2026-12-13
Source intent: confirmed interview (leadership/investor demo)
Code baseline: `cad_autoresearch` at `2ee2e8b`
Approved visual concept: `docs/demo-concept.html` (OpenCode-inspired, 2026-12-13)

## 1. Objective

Build a **demo-first frontend** whose first 10 seconds install one belief in a
leadership/investor audience: **the engineering rigor is defensible**. The hero
is one candidate evidence card — CAD preview, geometry hash, evaluator
name/version, valid/invalid verdict, and parent lineage. The demo opens on a
curated real-data state, then runs one candidate live so the card populates from
the actual engine.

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
5. The evidence card is the primary screen; process timeline and approval status
   are secondary panels, not the first impression.
6. CAD preview is the existing rendered PNG plus STEP/STL/FCStd downloads; no
   in-browser WebGL 3D viewer in V1.
7. The demo service runs locally on a single port; no auth, cloud, or database.
8. Approval stays `pending` in the demo; the live action is a run, not a human
   design approval.

## 3. Commands

```bash
# Start the demo frontend (curated real state from the store):
python3 cad_autoresearch/scripts/serve_demo.py --port 8780

# Tests (no browser or CAD required):
PYTHONPATH=. python3 -m unittest cad_autoresearch.tests.test_demo_api -v

# Demo operator script (manual, for the presenter):
# 1. open http://127.0.0.1:8780
# 2. wait for the evidence card to render
# 3. click "Run candidate"
# 4. watch states: proposal -> CAD -> evaluator -> recorded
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
      index.html
      styles.css
      app.js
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
  "artifacts": {"preview_png": "...", "step": "...", "validation_json": "..."},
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
- `GET /` — the single-page frontend.

## 6. Frontend design

### First screen (10-second impression)

- Full-viewport dark canvas.
- Header: `CAD-autoresearch` + one-line subtitle: "Autonomous fan engineering research system".
- Hero: one large evidence card, centered-left:
  - top row: `C1-001` + green `VALID` badge + `B0 → C1-001` lineage;
  - large CAD preview thumbnail on the left;
  - right column: geometry hash (monospace, shortened), evaluator name/version,
    measured value with unit, and one changed parameter;
  - footer: "Independent evaluator · Failures preserved · Reproducible hash".
- Bottom-right: one primary button, **Run candidate**, with restrained glow.
- No tables on the first screen.

### Live run interaction

- Clicking **Run candidate** starts a real geometry-only candidate via the M2 runner.
- Status chips animate through `proposing → CAD → evaluator → recorded`.
- On completion, the card updates with the new real record: hash, verdict,
  artifact links, and lineage. A subtle flash confirms the transition.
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
- **Manual demo checklist:** first-screen render, Run candidate flow, artifact links.
- No browser automation required for CI; browser check is a manual presenter step.

## 9. Boundaries

**Always:** use real store values; label missing data; preserve failures; serve
local only; run tests after each slice.

**Ask first:** live API calls, CFD during demo, adding npm/framework dependencies,
changing evaluators or engine logic, pushing to remote.

**Never:** fabricate metrics or hashes; call the classifier; auto-approve a design;
add auth/cloud; change baseline geometry; hide failed experiments.

## 10. Success criteria

1. First screen shows the evidence card within 10 seconds of opening the page.
2. Card contains CAD preview, geometry hash, evaluator, verdict, and lineage from real records.
3. "Run candidate" triggers a real geometry-only run and updates the card with a real record.
4. Status transitions are visible and honest; failures show reasons.
5. Dark mission-control visual tone; no tables above the fold.
6. No OpenCode API call, CFD run, classifier use, or fabricated value.
7. Tests pass; demo service starts with one command.
8. Approval remains `pending`; no auto-promotion.

## 11. Out of scope (deferred)

- React/Vite rewrite or npm toolchain.
- In-browser 3D viewer / WebGL.
- CFD or XFOIL live during the demo.
- Authentication, cloud deployment, multi-user state.
- Production approval UI or final CAD export in the demo.
- Engine/evaluator changes.

## 12. Open questions

1. Confirm zero-build vanilla frontend vs React/Vite (recommended: vanilla).
2. Confirm the live action uses geometry-only evaluation (recommended: yes, fast and real).
3. Confirm system fonts only, no CDN (recommended: yes, offline-safe).
4. Should the demo backend start from `experiments/C1` real campaign data, or a
   dedicated curated fixture directory (recommended: real `experiments/C1`)?
