"""Turn extraction results into tables: CSV files or one Excel workbook.

Three tables, whatever the schema:

    documents   one row per document: every top-level value, plus how many fields need
                review, the lowest confidence, rule failures and cost
    <list>      one table per top-level list of objects (line_items for invoices): one row
                per item, with the document it came from
    review      one row per field in the review queue: value, confidence, reason, quote

Nested objects are flattened with dots (address.city). Excel needs openpyxl
(`pip install "fieldwise[export]"`); CSV needs nothing.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


class ExportError(ValueError):
    pass


def _flat(schema: dict, data: Any, prefix: str = "") -> dict[str, Any]:
    """Scalars of an object schema as {dotted.name: value}; lists are left out."""
    out: dict[str, Any] = {}
    obj = data if isinstance(data, dict) else {}
    for name, sub in schema.get("properties", {}).items():
        key = f"{prefix}{name}"
        if sub.get("type") == "object":
            out.update(_flat(sub, obj.get(name), key + "."))
        elif sub.get("type") != "array":
            out[key] = obj.get(name)
    return out


def _lists(schema: dict) -> list[str]:
    return [n for n, s in schema.get("properties", {}).items()
            if s.get("type") == "array" and s.get("items", {}).get("type") == "object"]


def tables(results: list[dict], schema: dict) -> dict[str, tuple[list[str], list[list[Any]]]]:
    """{table name: (header, rows)} for a list of results as Extraction.to_json writes them."""
    scalars = list(_flat(schema, {}))
    head = ["document", *scalars, "fields_to_review", "lowest_confidence", "rules_failed",
            "cost_usd", "error"]
    docs = []
    lists = {name: [] for name in _lists(schema)}
    review = []
    for r in results:
        data = r.get("data") or {}
        flat = _flat(schema, data)
        confs = [f["confidence"] for f in r.get("fields", []) if f.get("confidence") is not None]
        failed = [v.get("rule") or v.get("message") for v in
                  r.get("rules", {}).get("violations", [])]
        docs.append([r.get("document"), *(flat[k] for k in scalars), len(r.get("review", [])),
                     min(confs) if confs else None, "; ".join(failed) or None,
                     r.get("stats", {}).get("cost_usd"), r.get("error")])
        for name in lists:
            item_schema = schema["properties"][name]["items"]
            for i, item in enumerate(data.get(name) or []):
                lists[name].append([r.get("document"), i + 1,
                                    *_flat(item_schema, item).values()])
        queued = set(r.get("review", []))
        for f in r.get("fields", []):
            if f["path"] in queued:
                review.append([r.get("document"), f["path"], _cell(f.get("value")),
                               f.get("confidence"), f.get("why") or f.get("detail") or None,
                               f.get("quote"), f.get("page")])
    out = {"documents": (head, docs)}
    for name, rows in lists.items():
        cols = list(_flat(schema["properties"][name]["items"], {}))
        out[name] = (["document", "row", *cols], rows)
    out["review"] = (["document", "field", "value", "confidence", "why", "quote", "page"], review)
    return out


def _cell(v: Any) -> Any:
    return json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v


def to_csv(table: tuple[list[str], list[list[Any]]], path: Path) -> Path:
    head, rows = table
    with path.open("w", newline="", encoding="utf-8-sig") as fh:  # BOM: Excel reads UTF-8
        w = csv.writer(fh)
        w.writerow(head)
        w.writerows([["" if c is None else c for c in row] for row in rows])
    return path


def to_xlsx(all_tables: dict[str, tuple[list[str], list[list[Any]]]], path: Path) -> Path:
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
    except ImportError as e:
        raise ExportError('Excel export needs openpyxl: pip install "fieldwise[export]"') from e
    wb = Workbook()
    wb.remove(wb.active)
    for name, (head, rows) in all_tables.items():
        ws = wb.create_sheet(name[:31])
        ws.append(head)
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="E8E6E1")
        for row in rows:
            ws.append([_cell(c) for c in row])
        ws.freeze_panes = "A2"
        for i, h in enumerate(head, 1):
            longest = max([len(str(h))] + [len(str(r[i - 1])) for r in rows[:200]
                                            if r[i - 1] is not None])
            ws.column_dimensions[ws.cell(1, i).column_letter].width = min(60, longest + 2)
    wb.save(path)
    return path


def load_results(folder: Path) -> list[dict]:
    files = sorted(folder.rglob("*.json")) if folder.is_dir() else [folder]
    out = []
    for f in files:
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(r, dict) and "data" in r and "fields" in r:
            out.append(r)
    if not out:
        raise ExportError(f"no extraction results in {folder}")
    return out


def export(results: list[dict], schema: dict, out: Path) -> list[Path]:
    """Write .xlsx (one workbook) or .csv (one file per table: out.csv, out.<table>.csv)."""
    all_tables = tables(results, schema)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() == ".xlsx":
        return [to_xlsx(all_tables, out)]
    if out.suffix.lower() != ".csv":
        raise ExportError("export to a .csv or .xlsx file")
    written = []
    for name, table in all_tables.items():
        path = out if name == "documents" else out.with_name(f"{out.stem}.{name}.csv")
        written.append(to_csv(table, path))
    return written
