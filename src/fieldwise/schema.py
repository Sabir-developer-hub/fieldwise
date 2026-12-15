"""Extraction schemas: a small, strict subset of JSON Schema.

A schema describes the JSON you want back:

    {"type": "object", "required": ["total"], "properties": {
        "invoice_number": {"type": "string"},
        "invoice_date":   {"type": "string", "format": "date"},
        "total":          {"type": "number", "description": "amount due, tax included"},
        "line_items":     {"type": "array", "items": {"type": "object", "properties": {...}}}}}

Supported: object, array, string (optionally "format": "date"), number, integer, boolean,
plus "description" and "required". Anything else is rejected up front, so a schema never
silently means something different from what the model is asked for.

The model never fills this schema directly. `evidence_schema` turns every value into
{"value", "page", "quote"}, so each field arrives with the text it was read from and can be
checked against the document (see grounding.py). `unwrap` turns the answer back into plain
data plus a flat list of fields.
"""

from __future__ import annotations

import contextlib
import json
import re
from dataclasses import dataclass
from datetime import date, datetime
from importlib import resources
from pathlib import Path
from typing import Any

SCALARS = ("string", "number", "integer", "boolean")
_KEYS = {"type", "description", "properties", "required", "items", "format", "title"}


class SchemaError(ValueError):
    pass


@dataclass
class Field:
    """One extracted value, with where it came from."""

    path: str  # "total", "line_items[0].amount"
    type: str
    format: str | None
    value: Any
    page: int | None
    quote: str | None
    required: bool = False
    status: str = "unchecked"  # set by grounding.check_fields
    detail: str = ""
    match: float | None = None  # how well a fuzzy quote matched the OCR text, 0-1
    confidence: float | None = None  # set by confidence.score
    why: str = ""  # the main reason confidence is below 1

    def to_json(self) -> dict:
        return {"path": self.path, "value": self.value, "page": self.page,
                "quote": self.quote, "status": self.status, "detail": self.detail,
                "confidence": self.confidence, "why": self.why}


def builtin_names() -> list[str]:
    return sorted(p.name[:-5] for p in resources.files("fieldwise.schemas").iterdir()
                  if p.name.endswith(".json"))


def load_schema(name_or_path: str) -> dict:
    """A built-in schema by name ("invoice") or a JSON file path."""
    p = Path(name_or_path)
    if p.suffix == ".json" or p.exists():
        if not p.is_file():
            raise SchemaError(f"schema file not found: {name_or_path}")
        schema = json.loads(p.read_text(encoding="utf-8"))
    elif name_or_path in builtin_names():
        text = resources.files("fieldwise.schemas").joinpath(f"{name_or_path}.json")
        schema = json.loads(text.read_text(encoding="utf-8"))
    else:
        raise SchemaError(f"unknown schema {name_or_path!r}: use a .json file or one of "
                          f"{', '.join(builtin_names())}")
    check_schema(schema)
    return schema


def check_schema(schema: dict, path: str = "$") -> None:
    _check_shape(schema, path)
    if path == "$":
        from fieldwise.rules import RuleError, check_rules

        try:
            check_rules(schema)
        except RuleError as e:
            raise SchemaError(str(e)) from e


def _check_shape(schema: dict, path: str) -> None:
    if not isinstance(schema, dict):
        raise SchemaError(f"{path}: expected an object")
    if path == "$" and schema.get("type") != "object":
        raise SchemaError("the top level of a schema must be {\"type\": \"object\"}")
    extra = set(schema) - _KEYS - ({"$schema", "rules"} if path == "$" else set())
    if extra:
        raise SchemaError(f"{path}: unsupported keys {sorted(extra)}")
    t = schema.get("type")
    if t == "object":
        props = schema.get("properties")
        if not isinstance(props, dict) or not props:
            raise SchemaError(f"{path}: an object needs non-empty \"properties\"")
        missing = set(schema.get("required", [])) - set(props)
        if missing:
            raise SchemaError(f"{path}: required names not in properties: {sorted(missing)}")
        for k, sub in props.items():
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
                raise SchemaError(f"{path}.{k}: property names must be identifiers")
            _check_shape(sub, f"{path}.{k}")
    elif t == "array":
        if "items" not in schema:
            raise SchemaError(f"{path}: an array needs \"items\"")
        if schema["items"].get("type") == "array":
            raise SchemaError(f"{path}: arrays of arrays are not supported")
        _check_shape(schema["items"], f"{path}[]")
    elif t in SCALARS:
        fmt = schema.get("format")
        if fmt not in (None, "date") or (fmt and t != "string"):
            raise SchemaError(f"{path}: only string fields may use \"format\": \"date\"")
    else:
        raise SchemaError(f"{path}: unsupported type {t!r}")


def evidence_schema(schema: dict) -> dict:
    """The schema the model fills: every scalar becomes {value, page, quote}."""
    t = schema["type"]
    if t == "object":
        props = {k: evidence_schema(v) for k, v in schema["properties"].items()}
        out = {"type": "object", "properties": props, "required": list(props)}
    elif t == "array":
        out = {"type": "array", "items": evidence_schema(schema["items"])}
    else:
        hint = schema.get("description", "")
        if schema.get("format") == "date":
            hint = (hint + " " if hint else "") + "(as YYYY-MM-DD)"
        value = {"type": [t, "null"]}
        if hint:
            value["description"] = hint
        out = {"type": "object", "required": ["value", "page", "quote"], "properties": {
            "value": value,
            "page": {"type": ["integer", "null"], "description": "page number the value is on"},
            "quote": {"type": ["string", "null"],
                      "description": "shortest exact text copied from the page that shows "
                                     "the value, e.g. its line"}}}
    if "description" in schema and t in ("object", "array"):
        out["description"] = schema["description"]
    return out


def unwrap(answer: Any, schema: dict, path: str = "",
           required: bool = False) -> tuple[Any, list[Field]]:
    """Plain data and the flat field list from the model's evidence-shaped answer."""
    t = schema["type"]
    if t == "object":
        answer = answer if isinstance(answer, dict) else {}
        data, fields = {}, []
        req = set(schema.get("required", []))
        for k, sub in schema["properties"].items():
            data[k], fs = unwrap(answer.get(k), sub, f"{path}.{k}" if path else k, k in req)
            fields += fs
        return data, fields
    if t == "array":
        items = answer if isinstance(answer, list) else []
        data, fields = [], []
        for i, item in enumerate(items):
            d, fs = unwrap(item, schema["items"], f"{path}[{i}]")
            data.append(d)
            fields += fs
        return data, fields
    leaf = answer if isinstance(answer, dict) else {"value": answer}
    page = leaf.get("page")
    quote = leaf.get("quote")
    value = normalize(leaf.get("value"), t, schema.get("format"))
    f = Field(path, t, schema.get("format"), value,
              page if isinstance(page, int) and not isinstance(page, bool) else None,
              quote if isinstance(quote, str) and quote.strip() else None, required)
    return value, [f]


# --- value normalisation --------------------------------------------------------------

_DATE_FORMATS = ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%m/%d/%Y", "%d.%m.%Y", "%d-%m-%Y",
                 "%B %d, %Y", "%b %d, %Y", "%d %B %Y", "%d %b %Y", "%B %d %Y", "%b %d %Y",
                 "%d %b, %Y", "%d %B, %Y")


def parse_dates(text: str) -> set[date]:
    """Every date `text` can be read as (both readings of 03/04/2026)."""
    text = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", text.strip().rstrip("."))
    out = set()
    for fmt in _DATE_FORMATS:
        with contextlib.suppress(ValueError):
            out.add(datetime.strptime(text, fmt).date())
    return out


def parse_number(text: str) -> float | None:
    """'1,234.50', '1.234,50', '$ 12', '(40.00)', 'EUR 9,5' -> float; None if not a number."""
    s = text.strip()
    neg = (s.startswith("(") and s.endswith(")")) or bool(re.match(r"^[^\d]*-\s*[\d.,]", s))
    s = re.sub(r"[^\d.,]", "", s).strip(".,")
    if not s:
        return None
    if "," in s and "." in s:  # the later separator is the decimal point
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:  # 1,234,567 is thousands; 9,5 is a decimal comma
        s = s.replace(",", "") if re.fullmatch(r"\d{1,3}(,\d{3})+", s) else s.replace(",", ".")
    elif s.count(".") > 1:  # 1.234.567
        s = s.replace(".", "")
    try:
        v = float(s)
    except ValueError:
        return None
    return -v if neg else v


def normalize(value: Any, t: str, fmt: str | None) -> Any:
    """Coerce common near-misses (numbers as strings, other date formats); else unchanged."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if t in ("number", "integer") and isinstance(value, str):
        n = parse_number(value)
        value = n if n is not None else value
    if t == "integer" and isinstance(value, float) and value.is_integer():
        value = int(value)
    if t == "number" and isinstance(value, int) and not isinstance(value, bool):
        value = float(value)
    if t == "string" and isinstance(value, str):
        value = value.strip()
        if fmt == "date":
            ds = parse_dates(value)
            if len(ds) == 1:
                value = ds.pop().isoformat()
    return value


def type_problem(f: Field) -> str | None:
    """Why the value does not fit its declared type, or None."""
    v = f.value
    if v is None:
        return "required value is missing" if f.required else None
    ok = {"string": isinstance(v, str),
          "number": isinstance(v, float),
          "integer": isinstance(v, int) and not isinstance(v, bool),
          "boolean": isinstance(v, bool)}[f.type]
    if not ok:
        return f"expected {f.type}, got {type(v).__name__} {v!r}"
    if f.format == "date" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        return f"not a YYYY-MM-DD date: {v!r}"
    return None
