#!/usr/bin/env python3
"""Inspect a generated validation report."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--report",
        default=str(
            REPO_ROOT / "cad_autoresearch" / "exports" / "B0" / "validation.json"
        ),
        help="validation.json path",
    )
    parser.add_argument("--json", action="store_true", help="print the full report")
    parser.add_argument(
        "--failed-only",
        action="store_true",
        help="print only failed checks",
    )
    args = parser.parse_args(argv)

    path = Path(args.report)
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"cannot read validation report: {exc}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"invalid validation report JSON: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print(f"Experiment: {report.get('experiment_id')}")
        print(f"Status:     {report.get('status')}")
        print(f"Summary:    {report.get('summary')}")
        measurements = report.get("measurements", {})
        for key in (
            "rotor_max_radius_mm",
            "measured_duct_radius_mm",
            "nominal_tip_clearance_mm",
            "envelope_clearance_mm",
            "min_nominal_section_thickness_mm",
            "min_measured_section_thickness_mm",
            "rotor_housing_common_volume_mm3",
        ):
            if key in measurements:
                print(f"  {key}: {measurements[key]}")
        print("\nChecks:")
        for check in report.get("checks", []):
            if args.failed_only and check.get("status") != "fail":
                continue
            print(
                f"  [{check.get('status').upper():4s}] {check.get('id'):44s} "
                f"{check.get('actual')} {check.get('unit', '')}"
            )
    return 0 if report.get("status") == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
