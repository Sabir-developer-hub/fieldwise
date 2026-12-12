"""OpenAI (and OpenAI-compatible servers via OPENAI_BASE_URL) with a json_schema format."""

from __future__ import annotations

import base64
import os
from collections.abc import Sequence
from typing import Any

from fieldwise.images import PageImage
from fieldwise.providers import parse_object
from fieldwise.types import Completion, Usage

DEFAULT_MODEL = os.environ.get("FIELDWISE_OPENAI_MODEL", "gpt-5.4-mini")


class OpenAIProvider:
    name = "openai"

    def __init__(self, model: str = DEFAULT_MODEL, max_tokens: int = 16000,
                 client: Any = None) -> None:
        if client is None:
            from openai import OpenAI
            client = OpenAI()  # reads OPENAI_API_KEY and OPENAI_BASE_URL
        self.client = client
        self.model = model
        self.max_tokens = max_tokens

    def complete(self, system: str, prompt: str, schema: dict,
                 images: Sequence[PageImage] = ()) -> Completion:
        content: Any = prompt
        if images:
            content = [{"type": "image_url", "image_url": {
                "url": f"data:{im.mime};base64,{base64.b64encode(im.data).decode()}"}}
                for im in images] + [{"type": "text", "text": prompt}]
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": content}],
            # strict mode would forbid optional keys; validation happens on our side anyway
            response_format={"type": "json_schema", "json_schema": {
                "name": "extraction", "schema": schema, "strict": False}},
            max_completion_tokens=self.max_tokens,
        )
        text = resp.choices[0].message.content or "" if resp.choices else ""
        u = resp.usage
        cached = 0
        if u and u.prompt_tokens_details and u.prompt_tokens_details.cached_tokens:
            cached = u.prompt_tokens_details.cached_tokens
        usage = Usage(input_tokens=(u.prompt_tokens - cached) if u else 0,
                      output_tokens=u.completion_tokens if u else 0, cache_read_tokens=cached)
        return Completion(parse_object(text), text, resp.model or self.model, usage)
