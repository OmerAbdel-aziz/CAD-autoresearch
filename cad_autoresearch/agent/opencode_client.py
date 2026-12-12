"""OpenCode API client for LLM proposals (no secrets stored in the repo)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from typing import Any, Mapping
import urllib.request


class ClientConfigError(ValueError):
    """Raised when OpenCode API configuration is missing."""


@dataclass(frozen=True)
class OpenCodeConfig:
    base_url: str
    api_key: str
    model: str


def load_client_config(env: Mapping[str, str] | None = None) -> OpenCodeConfig:
    source = os.environ if env is None else env
    missing = [
        name for name in ("OPENCODE_API_BASE_URL", "OPENCODE_API_KEY", "OPENCODE_MODEL")
        if not source.get(name)
    ]
    if missing:
        raise ClientConfigError(f"missing OpenCode API env vars: {', '.join(missing)}")
    return OpenCodeConfig(
        base_url=source["OPENCODE_API_BASE_URL"].rstrip("/"),
        api_key=source["OPENCODE_API_KEY"],
        model=source["OPENCODE_MODEL"],
    )


class OpenCodeClient:
    def __init__(
        self,
        config: OpenCodeConfig,
        *,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ):
        self.config = config
        self.temperature = temperature
        self.max_tokens = max_tokens

    def __call__(self, prompt: str, agent_config: Any = None) -> str:
        body = {
            "model": self.config.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        request = urllib.request.Request(
            f"{self.config.base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.config.api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
        try:
            return payload["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ClientConfigError(f"unexpected OpenCode API response: {exc}") from exc
