"""Replay recorded model replies, so a saved run can be re-checked without an API key.

`fieldwise eval --out` saves every model reply with its result. Replaying those replies
re-runs everything after the model (grounding, rules, the repair decision, scoring), which
is what the CI regression gate does: a change that makes the same replies score worse
fails the build.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

from fieldwise.images import PageImage
from fieldwise.types import Completion, Usage


class ReplayError(RuntimeError):
    pass


class ReplayProvider:
    name = "replay"

    def __init__(self, recording: list[dict[str, Any]], source: str = "recording") -> None:
        self.calls = list(recording)
        self.source = source
        self.model = recording[0]["model"] if recording else "replay"

    def complete(self, system: str, prompt: str, schema: dict,
                 images: Sequence[PageImage] = ()) -> Completion:
        if not self.calls:
            raise ReplayError(
                f"{self.source}: the code asked for more model calls than were recorded "
                "(did the repair logic change?); record a new run with a live provider")
        r = self.calls.pop(0)
        text = r.get("text") or json.dumps(r.get("data"))
        return Completion(r.get("data"), text, r["model"], Usage(**r.get("usage", {})),
                          seconds=r.get("seconds"))
