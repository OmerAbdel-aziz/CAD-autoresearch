"""Tests for the OpenCode API client without making network calls."""

import io
import json
import unittest
from unittest.mock import patch

from cad_autoresearch.agent.opencode_client import (
    ClientConfigError,
    OpenCodeClient,
    load_client_config,
)


class TestOpenCodeClient(unittest.TestCase):
    def test_missing_environment_is_rejected(self):
        with self.assertRaises(ClientConfigError):
            load_client_config({})

    def test_config_reads_environment(self):
        config = load_client_config(
            {
                "OPENCODE_API_BASE_URL": "http://localhost:9999/v1",
                "OPENCODE_API_KEY": "secret",
                "OPENCODE_MODEL": "opencode/model",
            }
        )

        self.assertEqual(config.base_url, "http://localhost:9999/v1")
        self.assertEqual(config.model, "opencode/model")
        self.assertEqual(config.api_key, "secret")

    def test_client_uses_mocked_transport(self):
        config = load_client_config(
            {
                "OPENCODE_API_BASE_URL": "http://localhost:9999/v1",
                "OPENCODE_API_KEY": "secret",
                "OPENCODE_MODEL": "opencode/model",
            }
        )
        response = {
            "choices": [{"message": {"content": '{"hypothesis": "ok"}'}}]
        }

        class FakeResponse(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with patch(
            "cad_autoresearch.agent.opencode_client.urllib.request.urlopen",
            return_value=FakeResponse(json.dumps(response).encode()),
        ) as urlopen:
            client = OpenCodeClient(config, temperature=0.0, max_tokens=100)
            text = client("prompt", None)

        self.assertEqual(text, '{"hypothesis": "ok"}')
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:9999/v1/chat/completions")
        self.assertEqual(request.headers.get("Authorization"), "Bearer secret")


if __name__ == "__main__":
    unittest.main()
