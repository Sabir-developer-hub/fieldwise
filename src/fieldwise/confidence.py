"""A confidence score for every extracted field, from evidence fieldwise already has.

No extra model calls: the score combines what the checks found.

    grounding     ok 1.0, fuzzy 0.75 scaled by how well the quote matched the OCR text,
                  no quote 0.3, quote or value not on the page 0.2
    rules         a field in a failed rule is halved, unless every value in the rule was
                  verified on the page (then the document is what does not add up)
    OCR damage    on scans and photos, a text value that looks like OCR output rather
                  than what is printed (words run together, "paper,black", a long run of
                  capitals with no spaces) is halved: grounding cannot catch these, because
                  the quote it checks against has the same damage
    empty fields  0.9 for an optional field left empty; nothing on the page proves a
                  field is absent, so this is never 1.0
    type problems 0: a missing required value, or a value of the wrong type

Fields below REVIEW_BELOW go to the review queue. `fieldwise eval` measures whether the
scores mean anything: how accurate each confidence band is, and how many wrong fields a
review threshold catches for how much review work.
"""

from __future__ import annotations

import re

from fieldwise.document import Document
from fieldwise.schema import Field, type_problem

REVIEW_BELOW = 0.7
STATUS = {"ok": 1.0, "fuzzy": 0.75, "no_quote": 0.3, "quote_not_found": 0.2,
          "value_not_in_quote": 0.2}
EMPTY = 0.9

_JOINED = [
    (re.compile(r"[a-z]{2}[A-Z][a-z]"), "words run together"),  # RavenwoodAnalytics
    (re.compile(r"[A-Za-z],[A-Za-z]"), "no space after a comma"),  # paper,black
    (re.compile(r"[a-z]{2}\.[A-Z][a-z]"), "no space after a full stop"),  # Lab.Equipment
    (re.compile(r"\d[A-Z][a-z]{2,}"), "a number run into a word"),  # 70565Stuttgart
    (re.compile(r"[a-z]{3,}\d|\d[a-z]{3,}"), "letters and digits run together"),  # lot1, of100
    (re.compile(r"[A-Z]{14,}"), "a long run of capitals with no spaces"),  # KESTRELOFFICE...
    (re.compile(r"[A-Za-z]{19,}"), "an unusually long word"),
]


def ocr_damage(value: str) -> str | None:
    """Why a text value looks like OCR output rather than what is printed, or None."""
    for pattern, why in _JOINED:
        if pattern.search(value):
            return why
    return None


def score(f: Field, doc: Document, in_failed_rule: bool = False,
          rule_as_printed: bool = False) -> tuple[float, str]:
    """(confidence 0-1, the main reason it is not 1.0, or "")."""
    if type_problem(f):
        return 0.0, type_problem(f) or ""
    if f.status == "empty":
        return EMPTY, "left empty: nothing on the page can confirm a field is absent"
    c = STATUS.get(f.status, 0.2)
    why = "" if f.status == "ok" else f.detail or f.status
    if f.status == "fuzzy" and f.match is not None:
        c *= f.match
    if in_failed_rule and not rule_as_printed:
        c *= 0.5
        why = "in a business rule that failed"
    if doc.ocr and f.type == "string" and f.format != "date" and isinstance(f.value, str) \
            and (damage := ocr_damage(f.value)):
        c *= 0.5
        why = f"looks like OCR damage: {damage}"
    return round(c, 2), why
