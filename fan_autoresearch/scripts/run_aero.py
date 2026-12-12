#!/usr/bin/env python3
"""Prepare or run 2D airfoil evaluation for one fan configuration."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from fan_autoresearch.aero.validation import write_aero_validation  # noqa: E402
from fan_autoresearch.aero.xfoil_adapter import XfoilEvaluator  # noqa: E402
from fan_autoresearch.aero.conditions import aoa_sweep, load_aero_conditions  # noqa: E402
from fan_autoresearch.aero.coordinates import write_station_coordinates  # noqa: E402
from fan_autoresearch.config import load_config  # noqa: E402
from fan_autoresearch.evaluation.report import write_json_atomic  # noqa: E402

CONFIGS = REPO_ROOT / "fan_autoresearch" / "configs"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(CONFIGS / "baseline_b0.json"))
    parser.add_argument("--conditions", default=str(CONFIGS / "aero_b0.json"))
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    conditions = load_aero_conditions(args.conditions)
    output = Path(args.output_dir) if args.output_dir else (
        REPO_ROOT / "fan_autoresearch" / "experiments" / "aero" / config.name
    )
    written = write_station_coordinates(config, conditions, output)
    summary = {
        "config": config.name,
        "dry_run": args.dry_run,
        "nu_m2_s": conditions.nu_m2_s,
        "aoa": {
            "min_deg": conditions.aoa_min_deg,
            "max_deg": conditions.aoa_max_deg,
            "step_deg": conditions.aoa_step_deg,
            "values": aoa_sweep(conditions),
        },
        "xfoil": {"ncrit": conditions.ncrit, "max_iterations": conditions.max_iterations},
        "stations": written["stations"],
        "limitations": [
            "2D section analysis only; no full-fan performance claim.",
            "Angle of attack is an independent sweep, not mapped from blade pitch.",
        ],
    }
    if not args.dry_run:
        result = XfoilEvaluator(conditions_path=args.conditions).evaluate(config, output)
        write_json_atomic(
            output / "aero_result.json",
            {
                "status": result.status,
                "checks": list(result.checks),
                "measurements": result.measurements,
                "limitations": list(result.limitations),
                "failure_reason": result.failure_reason,
                "provenance": result.provenance,
            },
        )
        write_aero_validation(config, result, output)
        summary["aero_status"] = result.status
    write_json_atomic(output / "summary.json", summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
