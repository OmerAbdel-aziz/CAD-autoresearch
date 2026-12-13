#!/usr/bin/env python3
"""Serve the demo landing page and live dashboard locally."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cad_autoresearch.demo.api import create_app  # noqa: E402
from cad_autoresearch.demo.run_bridge import RunBridge  # noqa: E402
from cad_autoresearch.demo.state import load_demo_config  # noqa: E402

import uvicorn  # noqa: E402

CONFIGS = REPO_ROOT / "cad_autoresearch" / "configs"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiments-dir", default=None)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8780)
    args = parser.parse_args(argv)
    root = Path(args.experiments_dir) if args.experiments_dir else (
        REPO_ROOT / "cad_autoresearch" / "experiments"
    )
    config = load_demo_config(CONFIGS / "demo_b0.json")
    bridge = RunBridge(root)
    uvicorn.run(create_app(root, config, bridge), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
