# Milestone 1 Task List

Status: complete — M1 closed 2026-12-12. All tasks and checkpoints verified.

## Phase 0 — Assessment and planning

- [x] Inspect repository, git status, Python, FreeCAD, WSL/display.
- [x] Identify existing ML entry point and preservation constraints.
- [x] Write spec and implementation plan.
- [x] Human approval of spec/plan and FreeCAD install route.

## Phase 1 — Pure foundation

- [x] Environment check script.
- [x] B0 JSON + parameter validation.
- [x] NACA 4-digit airfoil generator.
- [x] Radial station interpolation + blade section transforms.
- [x] Pure unit tests green.

### Checkpoint A
- [x] `pytest` pure tests pass without FreeCAD.
- [x] `generate_baseline.py --dry-run` succeeds.
- [x] Human review.

## Phase 2 — FreeCAD geometry

- [x] Install/verify FreeCAD in isolated `fan-cad` env.
- [x] Blade loft solid.
- [x] Hub + five-blade rotor fusion.
- [x] Housing solid.
- [x] Integration tests for solids.

### Checkpoint B
- [x] Blade/rotor/housing valid.
- [x] Rotor is one connected solid.
- [x] Actual clearance measured.
- [x] No rotor/housing interference.

## Phase 3 — Validation and exports

- [x] Geometry validator.
- [x] Clearance validator.
- [x] Validation report schema.
- [x] FCStd/STEP/STL exports.
- [x] Preview PNG from tessellation.
- [x] Experiment record.
- [x] End-to-end B0 run.

### Checkpoint C
- [x] All exports exist and are readable.
- [x] Validation passes.
- [x] Geometry hash reproducible.

## Phase 4 — Documentation and review

- [x] `fan_autoresearch/README.md`.
- [x] Append pointer to root README.
- [x] Full test run.
- [x] Artifact inspection.
- [x] Final report with limitations.
