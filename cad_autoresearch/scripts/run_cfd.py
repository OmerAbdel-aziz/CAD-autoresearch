#!/usr/bin/env python3
"""Prepare or run full-fan CFD evaluation for one configuration."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cad_autoresearch.cfd.case import build_case  # noqa: E402
from cad_autoresearch.cfd.conditions import load_cfd_conditions  # noqa: E402
from cad_autoresearch.cfd.openfoam_adapter import OpenFoamEvaluator  # noqa: E402
from cad_autoresearch.cfd.validation import write_cfd_validation  # noqa: E402
from cad_autoresearch.config import load_config  # noqa: E402
from cad_autoresearch.evaluation.report import write_json_atomic  # noqa: E402

CONFIGS = REPO_ROOT / "cad_autoresearch" / "configs"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=str(CONFIGS / "baseline_b0.json"))
    parser.add_argument("--conditions", default=str(CONFIGS / "cfd_b0.json"))
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    config = load_config(args.config)
    conditions = load_cfd_conditions(args.conditions)
    output = Path(args.output_dir) if args.output_dir else (
        REPO_ROOT / "cad_autoresearch" / "experiments" / "cfd" / config.name
    )
    case = build_case(config, conditions, output / "case")
    summary = {
        "config": config.name,
        "solver": conditions.solver,
        "rotating_zone": conditions.rotating_zone,
        "case_sha256": case["sha256"],
        "operating_points": conditions.inlet_velocities_m_s,
        "dry_run": args.dry_run,
    }
    if not args.dry_run:
        result = OpenFoamEvaluator(conditions_path=args.conditions).evaluate(config, output)
        write_json_atomic(
            output / "cfd_result.json",
            {
                "status": result.status,
                "checks": list(result.checks),
                "measurements": result.measurements,
                "limitations": list(result.limitations),
                "failure_reason": result.failure_reason,
                "provenance": result.provenance,
            },
        )
        write_cfd_validation(config, conditions, result, output)
        summary["cfd_status"] = result.status
    write_json_atomic(output / "summary.json", summary)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
