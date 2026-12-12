"""A scripted provider for offline tests."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from fieldwise.images import PageImage
from fieldwise.providers import parse_object
from fieldwise.types import Completion, Usage


class FakeProvider:
    name = "fake"
    model = "fake"

    def __init__(self, replies: list[dict[str, Any] | str]) -> None:
        self.replies = list(replies)
        self.prompts: list[str] = []
        self.schemas: list[dict] = []
        self.images: list[list[PageImage]] = []

    def complete(self, system: str, prompt: str, schema: dict,
                 images: Sequence[PageImage] = ()) -> Completion:
        self.prompts.append(prompt)
        self.schemas.append(schema)
        self.images.append(list(images))
        if not self.replies:
            raise RuntimeError("FakeProvider ran out of scripted replies")
        r = self.replies.pop(0)
        text = r if isinstance(r, str) else json.dumps(r)
        return Completion(parse_object(text), text, self.model,
                          Usage(input_tokens=len(prompt) // 4, output_tokens=len(text) // 4))


def evidence(value: Any, quote: str | None = None, page: int | None = 1) -> dict:
    """Build one evidence leaf, as a model would return it."""
    return {"value": value, "page": page if value is not None else None,
            "quote": quote if quote is not None else (str(value) if value is not None else None)}
