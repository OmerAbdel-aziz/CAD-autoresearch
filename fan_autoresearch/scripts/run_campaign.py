#!/usr/bin/env python3
"""Run or preview a deterministic geometry-only campaign."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fan_autoresearch.engine.campaign import dry_run_report, run_campaign  # noqa: E402

DEFAULT_DESIGN_SPACE = (
    REPO_ROOT / "fan_autoresearch" / "configs" / "design_space_b0.json"
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--design-space", default=str(DEFAULT_DESIGN_SPACE))
    parser.add_argument("--campaign", default="C1")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="list planned configurations, validity, and hashes without FreeCAD",
    )
    parser.add_argument("--resume", action="store_true", help="resume a campaign")
    parser.add_argument("--force", action="store_true", help="archive and rerun a campaign")
    parser.add_argument("--experiments-dir", default=None)
    parser.add_argument("--exports-dir", default=None)
    parser.add_argument("--max-experiments", type=int, default=None)
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument(
        "--evaluator",
        default="geometry-only",
        choices=("geometry-only", "xfoil-2d"),
    )
    args = parser.parse_args(argv)

    if args.dry_run:
        report = dry_run_report(args.design_space, args.campaign)
        print(
            f"Campaign {report['campaign_id']} dry run: "
            f"{report['total']} experiment points"
        )
        for entry in report["entries"]:
            status = "valid" if entry["config_valid"] else "config-invalid"
            digest = entry["geometry_hash"] or "-"
            changes = ", ".join(
                f"{key}={value['to']}" for key, value in entry["parameter_changes"].items()
            )
            print(f"  {entry['experiment_id']:>7}  {status:<13}  {digest}  {changes}")
        return 0

    report = run_campaign(
        args.design_space,
        args.campaign,
        experiments_dir=args.experiments_dir,
        exports_dir=args.exports_dir,
        max_experiments=args.max_experiments,
        force=args.force,
        render=not args.no_render,
        evaluator_name=args.evaluator,
    )
    print(f"Campaign {report['campaign_id']} complete: {report['total']} experiment points")
    print(f"  summary: {report['summary']}")
    print(f"  report:  experiments/{report['campaign_id']}/report.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
