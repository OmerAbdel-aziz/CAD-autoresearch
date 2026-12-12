#!/usr/bin/env python3
"""Generate or replay bounded LLM proposals for the next experiment."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cad_autoresearch.agent.context import build_context  # noqa: E402
from cad_autoresearch.agent.opencode_client import OpenCodeClient, load_client_config  # noqa: E402
from cad_autoresearch.agent.proposer import Proposer  # noqa: E402
from cad_autoresearch.agent.replay import compare_replay, load_replay, write_replay  # noqa: E402
from cad_autoresearch.agent.schema import load_agent_config, proposal_to_dict, validate_proposal  # noqa: E402
from cad_autoresearch.engine.design_space import load_design_space  # noqa: E402

CONFIGS = REPO_ROOT / "cad_autoresearch" / "configs"


def fake_responder(prompt: str, config):
    data = json.loads(prompt)
    known = data["known_experiments"]
    parent = next((item for item in known if item != "B0"), "B0")
    space = data["design_space"]
    parameter = sorted(space)[0]
    return json.dumps(
        {
            "campaign_id": data.get("campaign_id", "C1"),
            "parent_experiment": parent,
            "parameter_changes": {
                parameter: {
                    "from": next(
                        record["parameter_changes"][parameter]["from"]
                        for record in data["experiments"]
                        if parameter in record.get("parameter_changes", {})
                    ) if any(
                        parameter in record.get("parameter_changes", {})
                        for record in data["experiments"]
                    ) else space[parameter]["max"],
                    "to": space[parameter]["min"],
                }
            },
            "hypothesis": f"Probe the low bound of {parameter}",
            "expected_effect": "unknown; requires evaluation",
            "evidence": [parent],
        }
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign", default="C1")
    parser.add_argument("--experiments-dir", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--replay", default=None)
    args = parser.parse_args(argv)

    if args.replay:
        record = load_replay(args.replay)
        space = load_design_space(CONFIGS / "design_space_b0.json")
        data = json.loads(record["response"])
        stored = record["proposal"]
        data["model"] = stored.model
        data["prompt_sha256"] = stored.prompt_sha256
        data["response_sha256"] = stored.response_sha256
        known = set(stored.evidence) | {stored.parent_experiment}
        rebuilt = validate_proposal(data, space, known)
        print(json.dumps(compare_replay(record, rebuilt), indent=2, sort_keys=True))
        return 0

    experiments = Path(args.experiments_dir) if args.experiments_dir else (
        REPO_ROOT / "cad_autoresearch" / "experiments"
    )
    space = load_design_space(CONFIGS / "design_space_b0.json")
    config = load_agent_config(CONFIGS / "agent_b0.json")
    context = build_context(experiments, args.campaign)

    model = config.model or "opencode-dry-run"
    if args.dry_run:
        responder = fake_responder
    else:
        client_config = load_client_config()
        model = config.model or client_config.model
        responder = OpenCodeClient(
            client_config,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

    proposer = Proposer(space, responder=responder, model=model)
    proposal = proposer.propose(context)
    path = write_replay(
        experiments,
        args.campaign,
        proposal,
        proposer.last_prompt,
        proposer.last_response,
        {"model": proposal.model, "temperature": config.temperature},
    )
    print(json.dumps({
        "proposal": proposal_to_dict(proposal),
        "replay": str(path),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
