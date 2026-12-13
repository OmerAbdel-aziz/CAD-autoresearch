#!/usr/bin/env python3
"""Serve the production final-review dashboard locally."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cad_autoresearch.review.final_dashboard import create_final_app  # noqa: E402

import uvicorn  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiments-dir", default=None)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8766)
    args = parser.parse_args(argv)
    root = Path(args.experiments_dir) if args.experiments_dir else (
        REPO_ROOT / "cad_autoresearch" / "experiments"
    )
    uvicorn.run(create_final_app(root), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
