#!/usr/bin/env python3
"""Prepare the final review report and FDM screening."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cad_autoresearch.campaign.registry import Registry, load_registry  # noqa: E402
from cad_autoresearch.config import load_config  # noqa: E402
from cad_autoresearch.evaluation.report import write_json_atomic  # noqa: E402
from cad_autoresearch.review.compare import build_comparison, load_review_config  # noqa: E402
from cad_autoresearch.review.fdm import screen_fdm  # noqa: E402

CONFIGS = REPO_ROOT / "cad_autoresearch" / "configs"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", default="A2")
    parser.add_argument("--experiments-dir", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.experiments_dir) if args.experiments_dir else (
        REPO_ROOT / "cad_autoresearch" / "experiments"
    )
    review_config = load_review_config(CONFIGS / "review_b0.json")
    fan_config = load_config(CONFIGS / "baseline_b0.json")
    registry_path = (
        root / "experiments" / "autonomous" / args.campaign / "registry.json"
    )
    registry = load_registry(registry_path) if registry_path.is_file() else Registry(
        campaign_id=args.campaign, metric_name=None
    )
    report = build_comparison("B0", registry, root, review_config)
    fdm = screen_fdm(
        fan_config,
        {"min_measured_section_thickness_mm": 0.6592, "envelope_clearance_mm": 0.8137},
    )
    payload = {"comparison": report, "fdm": fdm, "dry_run": args.dry_run}
    if not args.dry_run:
        write_json_atomic(root / "final" / "report.json", report)
        write_json_atomic(root / "final" / "fdm.json", fdm)
    print(json.dumps(payload, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
