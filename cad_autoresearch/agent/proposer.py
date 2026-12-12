"""Bounded proposal construction from LLM responses."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Callable

from ..engine.design_space import DesignSpace
from .context import HistoryContext, context_to_prompt
from .schema import Proposal, ProposalError, validate_proposal

Responder = Callable[[str, Any], str | dict[str, Any]]


def _digest(text: str) -> str:
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


class Proposer:
    def __init__(
        self,
        space: DesignSpace,
        *,
        responder: Responder | None = None,
        model: str = "opencode-model",
        config: Any | None = None,
    ):
        self.space = space
        self.model = model
        self.config = config
        self.responder = responder
        self.last_prompt: str = ""
        self.last_response: str = ""

    def propose(self, context: HistoryContext) -> Proposal:
        prompt = context_to_prompt(context, self.space)
        self.last_prompt = prompt
        if self.responder is None:
            raise ProposalError(["no responder configured; use dry-run or the OpenCode client"])
        raw = self.responder(prompt, self.config)
        if isinstance(raw, dict):
            response_text = json.dumps(raw, sort_keys=True)
            self.last_response = response_text
            data = raw
        elif isinstance(raw, str):
            response_text = raw
            self.last_response = raw
            try:
                data = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise ProposalError([f"model response is not JSON: {exc.msg}"]) from exc
        else:
            raise ProposalError(["model response must be a JSON string or object"])

        if not isinstance(data, dict):
            raise ProposalError(["model response must be a JSON object"])
        data = dict(data)
        data.setdefault("model", self.model)
        data["prompt_sha256"] = _digest(prompt)
        data["response_sha256"] = _digest(response_text)
        return validate_proposal(data, self.space, set(context.known_experiments))
