#!/usr/bin/env python3
"""Generate and export the baseline B0 CAD experiment."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cad_autoresearch.cad.freecad_runtime import FreeCadUnavailableError  # noqa: E402
from cad_autoresearch.config import ConfigError, load_config  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        default=str(REPO_ROOT / "cad_autoresearch" / "configs" / "baseline_b0.json"),
        help="path to the design JSON",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="export directory (default: cad_autoresearch/exports/<name>)",
    )
    parser.add_argument(
        "--experiments",
        default=None,
        help="experiment-record root (default: cad_autoresearch/experiments)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="archive an existing non-empty output directory before regenerating",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate and print pure-Python geometry statistics; no FreeCAD",
    )
    parser.add_argument("--json", action="store_true", help="print JSON output")
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.dry_run:
        from cad_autoresearch.cad.generator import dry_run_summary

        summary = dry_run_summary(config)
        if args.json:
            print(json.dumps(summary, indent=2, sort_keys=True))
        else:
            print(f"B0 dry run OK: {config.name}")
            print(f"  blades:                 {summary['blade_count']}")
            print(f"  rotor envelope radius:  {summary['rotor_envelope_radius_mm']:.4f} mm")
            print(f"  duct radius:            {summary['duct_radius_mm']:.4f} mm")
            print(f"  nominal clearance:      {summary['nominal_tip_clearance_mm']:.4f} mm")
            print(f"  envelope clearance:     {summary['envelope_clearance_mm']:.4f} mm")
            print(
                "  min section thickness:  "
                f"{summary['min_measured_section_thickness_mm']:.4f} mm"
            )
            print(f"  root tangential gap:    {summary['root_tangential_gap_mm']:.4f} mm")
        return 0

    try:
        from cad_autoresearch.cad.generator import (
            GenerationResult,
            OutputExistsError,
            generate_baseline,
        )
    except Exception as exc:  # pragma: no cover - import-time environment issue
        print(f"failed to import CAD generator: {exc}", file=sys.stderr)
        return 2

    try:
        result: GenerationResult = generate_baseline(
            config_path=args.config,
            output_dir=args.output,
            experiments_dir=args.experiments,
            archive_existing=args.force,
        )
    except FreeCadUnavailableError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except OutputExistsError as exc:
        print(str(exc), file=sys.stderr)
        return 3
    except Exception as exc:
        print(f"B0 generation failed: {exc}", file=sys.stderr)
        return 1

    summary = {
        "experiment": result.experiment["experiment_id"],
        "status": result.status,
        "output_dir": str(result.output_dir),
        "artifacts": {name: str(path) for name, path in result.artifacts.items()},
        "summary": result.report.summary,
    }
    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"B0 generation {result.status.upper()}")
        print(f"  output: {result.output_dir}")
        print(f"  checks: {result.report.summary}")
        print(f"  experiment: {result.experiment['experiment_id']}")
        for name, path in result.artifacts.items():
            print(f"  {name:24s} {path}")
    return 0 if result.status == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
