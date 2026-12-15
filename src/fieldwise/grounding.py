"""Check every extracted value against the document text it claims to come from.

For each field the model returns a quote. A field is grounded when
1. the quote really is in the document (case and whitespace ignored), and
2. the value really is in the quote: the same number (1,234.50 == 1234.5), the same date
   (14 Mar 2026 == 2026-03-14) or the same words.

This catches the costly failures of extraction (a total from the wrong line, an invented
due date, a number misread from a neighbouring column) without any labelled data, on every
document, at no extra model cost. It cannot catch a quote and value that agree but are the
wrong field (the subtotal reported as the total); field-level evals do that.

On scans and photos the page text comes from OCR, which makes mistakes ("£25.87" read as
"f25.87", spaces dropped). There a quote that is not found exactly may still match the OCR
text approximately: that field is "fuzzy", counted as grounded but reported separately.

Statuses:
  ok                  quote found and the value is in it
  fuzzy               the same, but the quote only approximately matches OCR text
  empty               no value: the document does not show this field (fine if optional)
  no_quote            a value without a quote: unverifiable
  quote_not_found     the quote is not in the document (invented or paraphrased)
  value_not_in_quote  the quote is real but does not contain the value
"""

from __future__ import annotations

import re
from datetime import date

from fieldwise.document import Document
from fieldwise.schema import _DATE_FORMATS, Field, parse_dates, parse_number

GROUNDED = {"ok", "fuzzy", "empty"}
VERIFIED = {"ok", "fuzzy"}  # a value backed by text on the page
FUZZY_MIN_SCORE = 85  # rapidfuzz partial_ratio, 0-100, on punctuation-free text
FUZZY_MIN_LENGTH = 6  # shorter quotes must match exactly: too easy to match by chance

_NUMBER = re.compile(r"\(?-?\d[\d.,]*\d\)?|\d")
_DATE = re.compile(
    r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}"
    r"|\d{1,2}[-/.]\d{1,2}[-/.]\d{4}"
    r"|[A-Za-z]{3,9}\.? \d{1,2}(?:st|nd|rd|th)?,? \d{4}"
    r"|\d{1,2}(?:st|nd|rd|th)? [A-Za-z]{3,9}\.?,? \d{4}")


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text).casefold()


def _words(text: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", text.casefold()).split())


def _bare(text: str) -> str:
    return re.sub(r"\W+", "", text.casefold())


def find_quote(quote: str, doc: Document, page: int | None) -> int | None:
    """Page number (1-based) holding the quote, preferring the cited page; None if absent.

    Case and whitespace never matter. Punctuation is ignored only as a fallback, so a
    multi-line address quoted as "12 Elm St, Leeds" still matches "12 Elm St\nLeeds".
    """
    order = list(range(1, len(doc.pages) + 1))
    if page in order:
        order.remove(page)
        order.insert(0, page)
    for norm in (_squash, _bare):
        q = norm(quote)
        if not q:
            continue
        for n in order:
            if q in norm(doc.pages[n - 1]):
                return n
    return None


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def fuzzy_find_quote(quote: str, doc: Document, page: int | None) -> tuple[int, float] | None:
    """(page, score) where the quote approximately matches the OCR text, or None.

    Letters may differ (OCR noise), digits may not: "lot 3" never matches "lot 9", and a
    number the OCR read differently from the model is left for a person to check. The
    best-scoring page wins; on a tie, the cited page.
    """
    try:
        from rapidfuzz import fuzz
    except ImportError:  # pragma: no cover - installed with the scans extra
        return None
    q = _bare(quote)
    if len(q) < FUZZY_MIN_LENGTH:
        return None
    found = []
    for n, text in enumerate(doc.pages, 1):
        t = _bare(text)
        a = fuzz.partial_ratio_alignment(q, t)
        # the aligned window can clip a digit at its edge: look a few characters further
        near = t[max(0, a.dest_start - 3):a.dest_end + 3] if a else ""
        if a and a.score >= FUZZY_MIN_SCORE and _digits(q) in _digits(near):
            found.append((a.score, n == page, n))
    if not found:
        return None
    score, _, n = max(found)
    return n, score


def _date_squashed(iso: str, quote: str) -> bool:
    """The date printed in any supported format, ignoring spaces and punctuation, which
    OCR often loses ("5May2026", "June18,2026")."""
    try:
        d = date.fromisoformat(iso)
    except ValueError:
        return False
    q = _bare(quote)
    for fmt in _DATE_FORMATS:
        s = d.strftime(fmt)
        for form in (s, re.sub(r"\b0(\d)", r"\1", s)):  # 05 May and 5 May
            if (b := _bare(form)) and b in q:
                return True
    return False


def value_in_quote(f: Field, quote: str) -> bool:
    v = f.value
    if f.type in ("number", "integer", "boolean") and not isinstance(v, (int, float)) \
            or f.type == "string" and not isinstance(v, str):
        return False  # wrong type: reported by type_problem, never "grounded"
    if f.type in ("number", "integer"):
        nums = (parse_number(m) for m in _NUMBER.findall(quote))
        # sign is a printing convention: a discount shown as -12.00 is stored as 12.0
        return any(n is not None and abs(abs(n) - abs(v)) < 0.005 for n in nums)
    if f.format == "date":
        found = set()
        for m in _DATE.findall(quote):
            found |= parse_dates(re.sub(r"([A-Za-z]{3,9})\.", r"\1", m))
        return any(d.isoformat() == v for d in found) or _date_squashed(v, quote)
    if f.type == "boolean":
        return True  # a yes/no is read from context, not copied: the quote is the evidence
    w = _words(str(v))
    return bool(w) and (w in _words(quote) or _squash(str(v)) in _squash(quote))


def check_field(f: Field, doc: Document) -> Field:
    if f.value is None:
        f.status, f.detail = "empty", ""
    elif not f.quote:
        f.status, f.detail = "no_quote", "a value with no quote cannot be verified"
    else:
        found, fuzzy = find_quote(f.quote, doc, f.page), None
        if found is None and doc.ocr and (approx := fuzzy_find_quote(f.quote, doc, f.page)):
            found, fuzzy = approx
        if found is None:
            f.status, f.detail = "quote_not_found", "quote is not in the document"
        else:
            if f.page != found:
                f.detail = f"quote is on page {found}, not page {f.page}"
                f.page = found
            if value_in_quote(f, f.quote):
                f.status = "ok" if fuzzy is None else "fuzzy"
                f.match = None if fuzzy is None else round(fuzzy / 100, 3)
                if fuzzy is not None:
                    f.detail = (f.detail + "; " if f.detail else "") + \
                        f"quote matches the OCR text {fuzzy:.0f}%"
            else:
                f.status = "value_not_in_quote"
                f.detail = f"{f.value!r} does not appear in the quote"
    return f


def check_fields(fields: list[Field], doc: Document) -> list[Field]:
    return [check_field(f, doc) for f in fields]
