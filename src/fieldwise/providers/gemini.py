"""Google Gemini via google-genai, using a JSON response schema."""

from __future__ import annotations

import os
from collections.abc import Sequence
from typing import Any

from fieldwise.images import PageImage
from fieldwise.providers import parse_object
from fieldwise.types import Completion, Usage

DEFAULT_MODEL = os.environ.get("FIELDWISE_GEMINI_MODEL", "gemini-3.1-flash-lite")
REQUEST_TIMEOUT_MS = 120_000


class GeminiProvider:
    name = "gemini"

    def __init__(self, model: str = DEFAULT_MODEL, max_tokens: int = 16000,
                 client: Any = None) -> None:
        from google import genai
        from google.genai import types

        self.types = types
        self.model = model
        self.max_tokens = max_tokens
        # Reads GEMINI_API_KEY (or GOOGLE_API_KEY) from the environment.
        self.client = client or genai.Client(http_options=types.HttpOptions(
            timeout=REQUEST_TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=3)))

    def complete(self, system: str, prompt: str, schema: dict,
                 images: Sequence[PageImage] = ()) -> Completion:
        t = self.types
        config: dict[str, Any] = {"system_instruction": system,
                                  "response_mime_type": "application/json",
                                  "max_output_tokens": self.max_tokens}
        if "response_json_schema" in t.GenerateContentConfig.model_fields:
            config["response_json_schema"] = schema
        else:  # older google-genai: no schema enforcement, the prompt carries the shape
            prompt += "\n\nReturn JSON matching this schema:\n" + str(schema)
        contents: Any = prompt
        if images:
            contents = [t.Part.from_bytes(data=im.data, mime_type=im.mime) for im in images]
            contents.append(prompt)
        resp = self.client.models.generate_content(
            model=self.model, contents=contents, config=t.GenerateContentConfig(**config))
        text = resp.text or ""
        um = resp.usage_metadata
        cached = (um.cached_content_token_count or 0) if um else 0
        usage = Usage(
            input_tokens=((um.prompt_token_count or 0) - cached) if um else 0,
            output_tokens=((um.candidates_token_count or 0) + (um.thoughts_token_count or 0))
            if um else 0,
            cache_read_tokens=cached)
        return Completion(parse_object(text), text, resp.model_version or self.model, usage)
