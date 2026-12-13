#!/usr/bin/env python3
"""Record explicit human approval of a final design."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cad_autoresearch.campaign.registry import load_registry  # noqa: E402
from cad_autoresearch.review.approval import approve  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", default="A2")
    parser.add_argument("--experiments-dir", default=None)
    parser.add_argument("--reviewer", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--rationale", required=True)
    parser.add_argument("--supersede", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.experiments_dir) if args.experiments_dir else (
        REPO_ROOT / "cad_autoresearch" / "experiments"
    )
    registry_path = root / "experiments" / "autonomous" / args.campaign / "registry.json"
    registry = load_registry(registry_path)
    record = approve(
        root,
        args.reviewer,
        args.candidate,
        args.rationale,
        registry,
        supersede=args.supersede,
    )
    print(json.dumps(record, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
