#!/usr/bin/env python3
"""Run a budgeted autonomous campaign (dry-run uses fakes only)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cad_autoresearch.aero.xfoil_adapter import XfoilEvaluator  # noqa: E402
from cad_autoresearch.agent.opencode_client import OpenCodeClient, load_client_config  # noqa: E402
from cad_autoresearch.agent.proposer import Proposer  # noqa: E402
from cad_autoresearch.campaign.budgets import load_campaign_config  # noqa: E402
from cad_autoresearch.campaign.runner import run_autonomous  # noqa: E402
from cad_autoresearch.cad.generator import generate_design  # noqa: E402
from cad_autoresearch.cfd.openfoam_adapter import OpenFoamEvaluator  # noqa: E402
from cad_autoresearch.config import load_config  # noqa: E402
from cad_autoresearch.engine.design_space import baseline_point, load_design_space  # noqa: E402
from cad_autoresearch.engine.evaluator import EvaluationResult, GeometryEvaluator  # noqa: E402

CONFIGS = REPO_ROOT / "cad_autoresearch" / "configs"


class FakeEvaluator:
    name = "openfoam-cfd"
    version = "0.1.0"
    protocol_version = "evaluator-v1"

    def __init__(self):
        self.calls = 0

    def evaluate(self, config, artifacts_dir):
        self.calls += 1
        return EvaluationResult(
            "pass", (),
            {"efficiency": 0.40 + 0.01 * self.calls},
            (), None,
            {"name": self.name, "version": self.version,
             "protocol_version": self.protocol_version},
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", default="A2")
    parser.add_argument("--experiments-dir", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument(
        "--evaluator",
        default="geometry-only",
        choices=("geometry-only", "xfoil-2d", "openfoam-cfd"),
    )
    args = parser.parse_args(argv)

    root = Path(args.experiments_dir) if args.experiments_dir else (
        REPO_ROOT / "cad_autoresearch" / "experiments"
    )
    space = load_design_space(CONFIGS / "design_space_b0.json")
    point = baseline_point(space)
    point["airfoil.max_camber"] = 0.02
    config = load_campaign_config(CONFIGS / "campaign_b0.json")
    fan_config = load_config(CONFIGS / "baseline_b0.json")

    if args.dry_run:
        proposer = lambda context: dict(point)
        evaluator = FakeEvaluator()
        generator = lambda **kwargs: None
    else:
        client_config = load_client_config()
        proposer = Proposer(
            space,
            responder=OpenCodeClient(client_config, temperature=0.0, max_tokens=4096),
            model=client_config.model,
        )
        evaluator = {
            "geometry-only": GeometryEvaluator,
            "xfoil-2d": XfoilEvaluator,
            "openfoam-cfd": OpenFoamEvaluator,
        }[args.evaluator]()
        generator = generate_design

    report = run_autonomous(
        root,
        args.campaign,
        proposer=proposer,
        evaluator=evaluator,
        fan_config=fan_config,
        design_space=space,
        config=config,
        force=args.force,
        generator=generator,
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
