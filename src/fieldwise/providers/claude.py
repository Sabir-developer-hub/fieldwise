"""Anthropic Claude: the schema becomes a tool the model is required to call."""

from __future__ import annotations

import json
import os
from typing import Any

from fieldwise.types import Completion, Usage

DEFAULT_MODEL = os.environ.get("FIELDWISE_CLAUDE_MODEL", "claude-haiku-5-5")
TOOL = "record_extraction"


class ClaudeProvider:
    name = "claude"

    def __init__(self, model: str = DEFAULT_MODEL, max_tokens: int = 16000,
                 client: Any = None) -> None:
        if client is None:
            import anthropic
            client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
        self.client = client
        self.model = model
        self.max_tokens = max_tokens

    def complete(self, system: str, prompt: str, schema: dict) -> Completion:
        resp = self.client.messages.create(
            model=self.model, max_tokens=self.max_tokens, system=system,
            messages=[{"role": "user", "content": prompt}],
            tools=[{"name": TOOL, "description": "Record the extracted fields.",
                    "input_schema": schema}],
            tool_choice={"type": "tool", "name": TOOL},
        )
        data = next((b.input for b in resp.content if b.type == "tool_use"), None)
        u = resp.usage
        usage = Usage(u.input_tokens, u.output_tokens, u.cache_read_input_tokens or 0,
                      u.cache_creation_input_tokens or 0)
        return Completion(data if isinstance(data, dict) else None,
                          json.dumps(data) if data is not None else "", resp.model, usage)
