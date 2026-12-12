"""Structured-output providers.

Every provider does one thing: send a system prompt and a document, get back a JSON
object shaped like the given JSON Schema. Page images, when given, go with the prompt
(scans and photos on the vision and hybrid routes). Each uses its API's native mechanism
(Gemini response schema, OpenAI json_schema response format, Claude forced tool call),
and all of them may still return broken JSON, which extract.py handles.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any, Protocol

from fieldwise.images import PageImage
from fieldwise.types import Completion

PROVIDERS = ("gemini", "openai", "claude")


class Provider(Protocol):
    name: str
    model: str

    def complete(self, system: str, prompt: str, schema: dict,
                 images: Sequence[PageImage] = ()) -> Completion: ...


def parse_object(text: str) -> dict[str, Any] | None:
    """A JSON object from model text, tolerating a ```json fence; None if it is not one."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else ""
        t = t.rsplit("```", 1)[0]
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def get_provider(name: str, model: str | None = None, **kwargs: Any) -> Provider:
    kw = {"model": model, **kwargs} if model else kwargs
    if name == "gemini":
        from fieldwise.providers.gemini import GeminiProvider
        return GeminiProvider(**kw)
    if name == "openai":
        from fieldwise.providers.openai import OpenAIProvider
        return OpenAIProvider(**kw)
    if name == "claude":
        from fieldwise.providers.claude import ClaudeProvider
        return ClaudeProvider(**kw)
    raise ValueError(f"unknown provider {name!r}: choose one of {', '.join(PROVIDERS)}")
