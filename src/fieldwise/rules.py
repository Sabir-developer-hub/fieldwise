"""Business rules: checks that extracted values agree with each other.

Rules live in the schema under "rules" and come in three kinds:

    {"sum": ["line_items[].amount"], "equals": "subtotal"}
    {"sum": ["subtotal", "tax"], "minus": ["discount"], "equals": "total"}
    {"row": "line_items", "product": ["quantity", "unit_price"], "equals": "amount"}
    {"date_order": ["invoice_date", "due_date"]}

A path may use [] to mean "every item of this list". Optional "name" and "tolerance"
(default 0.011, so cents rounding passes) are allowed on any rule.

Null handling, chosen so a missing optional field never causes a false alarm:
  - sum: a null term counts as 0 (no tax printed means no tax); the rule is skipped if the
    target is null or every term is null.
  - row: rows with any null among the three values are skipped.
  - date_order: skipped unless both dates are present.

A violation does not say which value is wrong, only which values disagree. The repair
round (extract.py) re-reads exactly those fields; grounding stops the model from "fixing"
the arithmetic by inventing a number that is not printed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

DEFAULT_TOLERANCE = 0.011
KINDS = ("sum", "row", "date_order")


class RuleError(ValueError):
    pass


@dataclass
class Violation:
    rule: str
    message: str
    paths: list[str]
    # Set after grounding: every value in this rule was verified against the page text,
    # so the document itself most likely does not add up (a vendor error, not a misread).
    as_printed: bool = False

    def to_json(self) -> dict:
        return {"rule": self.rule, "message": self.message, "paths": self.paths,
                "as_printed": self.as_printed}


# --- paths -----------------------------------------------------------------------------

def _schema_at(schema: dict, path: str) -> dict | None:
    """The sub-schema a rule path points at ("line_items[].amount"), or None."""
    node = schema
    for part in path.split("."):
        many = part.endswith("[]")
        name = part[:-2] if many else part
        if node.get("type") != "object" or name not in node.get("properties", {}):
            return None
        node = node["properties"][name]
        if many:
            if node.get("type") != "array":
                return None
            node = node["items"]
    return node


def resolve(data: Any, path: str, prefix: str = "") -> list[tuple[str, Any]]:
    """(concrete path, value) pairs for a rule path; [] expands over list items."""
    head, _, rest = path.partition(".")
    many = head.endswith("[]")
    name = head[:-2] if many else head
    value = data.get(name) if isinstance(data, dict) else None
    here = f"{prefix}.{name}" if prefix else name
    if many:
        items = value if isinstance(value, list) else []
        out = []
        for i, item in enumerate(items):
            out += resolve(item, rest, f"{here}[{i}]") if rest else [(f"{here}[{i}]", item)]
        return out
    return resolve(value, rest, here) if rest else [(here, value)]


def _num(v: Any) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


# --- checking schemas ------------------------------------------------------------------

def _need(base: dict, path: str, want: str, where: str) -> None:
    node = _schema_at(base, path) if isinstance(path, str) else None
    ok = node is not None and (
        node.get("type") in ("number", "integer") if want == "number"
        else node.get("format") == "date")
    if not ok:
        raise RuleError(f"{where}: {path!r} is not a {want} field in the schema")


def check_rules(schema: dict) -> None:
    rules = schema.get("rules", [])
    if not isinstance(rules, list):
        raise RuleError("\"rules\" must be a list")
    for i, r in enumerate(rules):
        where = f"rules[{i}]"
        if not isinstance(r, dict):
            raise RuleError(f"{where}: expected an object")
        kinds = [k for k in KINDS if k in r]
        if len(kinds) != 1:
            raise RuleError(f"{where}: needs exactly one of {', '.join(KINDS)}")
        kind = kinds[0]
        allowed = {"name", "tolerance", kind} | (
            {"equals", "minus"} if kind == "sum" else {"product", "equals"} if kind == "row"
            else set())
        extra = set(r) - allowed
        if extra:
            raise RuleError(f"{where}: unsupported keys {sorted(extra)}")


        if kind == "sum":
            terms = r["sum"] + r.get("minus", [])
            if not isinstance(r["sum"], list) or not r["sum"] or "equals" not in r:
                raise RuleError(f"{where}: sum needs a non-empty list and \"equals\"")
            for p in [*terms, r["equals"]]:
                _need(schema, p, "number", where)
            if "[]" in r["equals"]:
                raise RuleError(f"{where}: \"equals\" must be a single field")
        elif kind == "row":
            items = _schema_at(schema, r["row"] + "[]")
            prod = r.get("product")
            if items is None or items.get("type") != "object":
                raise RuleError(f"{where}: {r['row']!r} is not a list of objects")
            if not (isinstance(prod, list) and len(prod) >= 2 and "equals" in r):
                raise RuleError(f"{where}: row needs \"product\" (2+ fields) and \"equals\"")
            for p in [*prod, r["equals"]]:
                _need(items, p, "number", where)
        else:
            pair = r["date_order"]
            if not (isinstance(pair, list) and len(pair) == 2):
                raise RuleError(f"{where}: date_order needs [earlier, later]")
            for p in pair:
                _need(schema, p, "date", where)


# --- running rules ---------------------------------------------------------------------

def _fmt(v: float) -> str:
    return f"{v:,.2f}"


def describe(r: dict) -> str:
    if "name" in r:
        return r["name"]
    if "sum" in r:
        terms = " + ".join(r["sum"]) + "".join(f" - {m}" for m in r.get("minus", []))
        return f"{terms} = {r['equals']}"
    if "row" in r:
        return f"{r['row']}: {' x '.join(r['product'])} = {r['equals']}"
    return f"{r['date_order'][0]} <= {r['date_order'][1]}"


def run_rules(schema: dict, data: dict) -> tuple[int, list[Violation]]:
    """(number of rules that could be checked, violations)."""
    checked, out = 0, []
    for r in schema.get("rules", []):
        name, tol = describe(r), float(r.get("tolerance", DEFAULT_TOLERANCE))
        if "sum" in r:
            plus = [x for p in r["sum"] for x in resolve(data, p)]
            minus = [x for p in r.get("minus", []) for x in resolve(data, p)]
            (target_path, target), = resolve(data, r["equals"])
            target = _num(target)
            if target is None or all(_num(v) is None for _, v in plus + minus):
                continue
            checked += 1
            got = sum(_num(v) or 0 for _, v in plus) - sum(_num(v) or 0 for _, v in minus)
            if abs(got - target) > tol:
                paths = [p for p, v in plus + minus if _num(v) is not None] + [target_path]
                out.append(Violation(name, f"{name}: the parts add up to {_fmt(got)} but "
                                           f"{r['equals']} is {_fmt(target)}", paths))
        elif "row" in r:
            for row_path, row in resolve(data, r["row"] + "[]"):
                vals = [_num(row.get(k)) if isinstance(row, dict) else None
                        for k in [*r["product"], r["equals"]]]
                if any(v is None for v in vals):
                    continue
                checked += 1
                product = 1.0
                for v in vals[:-1]:
                    product *= v
                if abs(product - vals[-1]) > tol:
                    paths = [f"{row_path}.{k}" for k in [*r["product"], r["equals"]]]
                    out.append(Violation(name, f"{row_path}: {' x '.join(map(_fmt, vals[:-1]))}"
                                               f" = {_fmt(product)}, but {r['equals']} is "
                                               f"{_fmt(vals[-1])}", paths))
        else:
            (p1, d1), = resolve(data, r["date_order"][0])
            (p2, d2), = resolve(data, r["date_order"][1])
            if not (isinstance(d1, str) and isinstance(d2, str)):
                continue
            checked += 1
            if d1 > d2:  # ISO dates compare correctly as strings
                out.append(Violation(name, f"{p2} ({d2}) is before {p1} ({d1})", [p1, p2]))
    return checked, out
