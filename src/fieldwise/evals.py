"""Score extractions against answer keys, field by field.

An answer key is a JSON file next to the document, holding the correct data for the schema
(keys starting with "_" are notes, not fields). Each field gets one outcome:

    exact     the value is exactly right
    match     right apart from letter case, spacing or punctuation ("ACME LTD." vs "Acme Ltd")
    empty     correctly left empty: the document does not have it
    wrong     a different value
    missed    left empty, but the document has it
    invented  filled, but the document does not have it

exact, match and empty count as correct. Line items are compared row by row in document
order, so a skipped row shows up as missed fields and an extra row as invented ones.

An answer key can also list "_expected_violations": rules that should fail because the
document itself does not add up. The scorer checks they were flagged, and counts rule
failures on any other document as false alarms.
"""

from __future__ import annotations

import json
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fieldwise.schema import parse_dates, parse_number

OUTCOMES = ("exact", "match", "empty", "wrong", "missed", "invented")
CORRECT = frozenset({"exact", "match", "empty"})
NUMBER_TOLERANCE = 0.005


# --- one field -------------------------------------------------------------------------

def _fold(s: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", s.casefold()).split())


def compare(value: Any, truth: Any, t: str, fmt: str | None = None) -> str:
    """The outcome for one field (see the module docstring)."""
    if truth is None:
        return "empty" if value is None else "invented"
    if value is None:
        return "missed"
    if t in ("number", "integer"):
        v = parse_number(value) if isinstance(value, str) else value
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return "wrong"
        return "exact" if abs(v - truth) < NUMBER_TOLERANCE else "wrong"
    if t == "boolean":
        return "exact" if value is truth else "wrong"
    if value == truth:
        return "exact"
    if not isinstance(value, str):
        return "wrong"
    if fmt == "date":
        return "match" if parse_dates(str(truth)) & parse_dates(value) else "wrong"
    return "match" if _fold(value) == _fold(str(truth)) else "wrong"


def leaves(schema: dict, data: Any, prefix: str = "") -> dict[str, tuple[str, str | None, Any]]:
    """{path: (type, format, value)} for every scalar the schema describes in `data`."""
    t = schema.get("type")
    if t == "object":
        out: dict[str, tuple[str, str | None, Any]] = {}
        obj = data if isinstance(data, dict) else {}
        for name, sub in schema.get("properties", {}).items():
            out.update(leaves(sub, obj.get(name), f"{prefix}.{name}" if prefix else name))
        return out
    if t == "array":
        rows = data if isinstance(data, list) else []
        out = {}
        for i, row in enumerate(rows):
            out.update(leaves(schema["items"], row, f"{prefix}[{i}]"))
        return out
    return {prefix: (t, schema.get("format"), data)}


def _generic(path: str) -> str:
    return re.sub(r"\[\d+\]", "[]", path)


@dataclass
class FieldScore:
    path: str
    outcome: str
    truth: Any
    value: Any
    flagged: bool = False  # the extraction put this field in the review queue
    confidence: float | None = None  # None: the field is not in the answer at all

    @property
    def correct(self) -> bool:
        return self.outcome in CORRECT


def score_fields(schema: dict, data: dict, truth: dict,
                 review: set[str] | frozenset[str] = frozenset(),
                 confidences: dict[str, float] | None = None) -> list[FieldScore]:
    want = leaves(schema, truth)
    got = leaves(schema, data)
    out = []
    for path in list(want) + [p for p in got if p not in want]:
        t, fmt, tv = want.get(path) or got[path]
        v = got[path][2] if path in got else None
        if path not in want:
            tv = None
        out.append(FieldScore(path, compare(v, tv, t, fmt), tv, v, path in review,
                              (confidences or {}).get(path)))
    return out


# --- one document ----------------------------------------------------------------------

@dataclass
class DocScore:
    case: str  # "invoices/invoice-001"
    fields: list[FieldScore]
    expected_violations: list[str] = field(default_factory=list)
    violations: list[str] = field(default_factory=list)
    cost: float | None = None
    seconds: float = 0.0
    pages: int = 0
    calls: int = 0
    repaired: bool = False
    error: str | None = None

    @property
    def correct(self) -> int:
        return sum(f.correct for f in self.fields)

    @property
    def perfect(self) -> bool:
        return self.error is None and all(f.correct for f in self.fields)

    @property
    def caught(self) -> bool:
        """Every expected rule failure was flagged."""
        return set(self.expected_violations) <= set(self.violations)

    @property
    def false_alarms(self) -> list[str]:
        return [v for v in self.violations if v not in self.expected_violations]


def score_result(case: str, schema: dict, result: dict, truth: dict) -> DocScore:
    """Score one saved extraction result (as Extraction.to_json writes it)."""
    stats = result.get("stats", {})
    return DocScore(
        case, score_fields(schema, result.get("data") or {}, truth, set(result.get("review", [])),
                           {f["path"]: f["confidence"] for f in result.get("fields", [])
                            if f.get("confidence") is not None}),
        list(truth.get("_expected_violations", [])),
        [v["rule"] for v in result.get("rules", {}).get("violations", [])],
        stats.get("cost_usd"), stats.get("seconds", 0.0), stats.get("pages", 0),
        stats.get("calls", 0), bool(result.get("repair", {}).get("accepted")),
        result.get("error"))


def score_failure(case: str, schema: dict, truth: dict, error: str) -> DocScore:
    """A document the extraction failed on: every field it should have found is missed."""
    return DocScore(case, score_fields(schema, {}, truth),
                    list(truth.get("_expected_violations", [])), error=error)


# --- a whole run -----------------------------------------------------------------------

def _rate(n: int, d: int) -> float | None:
    return round(n / d, 4) if d else None


def summarize(docs: list[DocScore]) -> dict:
    fields = [f for d in docs for f in d.fields]
    outcomes = {o: sum(f.outcome == o for f in fields) for o in OUTCOMES}
    correct = sum(outcomes[o] for o in CORRECT)
    present = [f for f in fields if f.truth is not None]
    wrong = [f for f in fields if not f.correct]
    flagged = [f for f in fields if f.flagged]

    per_field: dict[str, dict[str, int]] = {}
    for f in fields:
        s = per_field.setdefault(_generic(f.path), {"n": 0, "correct": 0, "exact": 0})
        s["n"] += 1
        s["correct"] += f.correct
        s["exact"] += f.outcome in ("exact", "empty")

    with_errors = [d for d in docs if d.expected_violations]
    costs = [d.cost for d in docs if d.cost is not None]
    seconds = sorted(d.seconds for d in docs if d.error is None)
    pages = sum(d.pages for d in docs)
    return {
        "documents": len(docs),
        "fields": len(fields),
        "accuracy": _rate(correct, len(fields)),
        "exact_accuracy": _rate(outcomes["exact"] + outcomes["empty"], len(fields)),
        "value_accuracy": _rate(sum(f.correct for f in present), len(present)),
        "documents_perfect": sum(d.perfect for d in docs),
        "documents_failed": sum(d.error is not None for d in docs),
        "outcomes": outcomes,
        "review": {"wrong_fields": len(wrong), "wrong_flagged": sum(f.flagged for f in wrong),
                   "flagged": len(flagged),
                   "flagged_correct": sum(f.correct for f in flagged)},
        "rules": {"documents_with_printed_errors": len(with_errors),
                  "caught": sum(d.caught for d in with_errors),
                  "false_alarm_documents": sum(bool(d.false_alarms) for d in docs)},
        "repair": {"accepted": sum(d.repaired for d in docs),
                   "calls": sum(d.calls for d in docs)},
        "cost": {"total_usd": round(sum(costs), 6) if costs else None,
                 "per_document_usd": round(sum(costs) / len(costs), 6) if costs else None,
                 "per_page_usd": round(sum(costs) / pages, 6) if costs and pages else None,
                 "pages": pages},
        "latency": {"mean_s": round(statistics.fmean(seconds), 2) if seconds else None,
                    "p95_s": round(seconds[min(len(seconds) - 1,
                                               int(0.95 * len(seconds)))], 2)
                    if seconds else None},
        "confidence": calibration(fields),
        "per_field": dict(sorted(per_field.items())),
    }


# --- does confidence mean anything? ----------------------------------------------------

BANDS = ((0.0, 0.5), (0.5, 0.7), (0.7, 0.9), (0.9, 1.0), (1.0, 1.01))
THRESHOLDS = (0.5, 0.7, 0.8, 0.95, 1.0)


def calibration(fields: list[FieldScore]) -> dict:
    """Accuracy by confidence band, how well confidence separates right from wrong, and
    what each review threshold would catch for how much review work."""
    scored = [f for f in fields if f.confidence is not None]
    wrong = [f for f in fields if not f.correct]
    bands = []
    for lo, hi in BANDS:
        inside = [f for f in scored if lo <= f.confidence < hi]
        label = "1.0" if lo == 1.0 else f"{lo:.1f}-{hi:.1f}"
        bands.append({"band": label, "fields": len(inside),
                      "correct": sum(f.correct for f in inside)})
    curve = []
    for t in THRESHOLDS:
        flagged = [f for f in scored if f.confidence < t]
        curve.append({"review_below": t, "fields_reviewed": len(flagged),
                      "wrong_caught": sum(not f.correct for f in flagged)})
    return {"fields": len(scored), "wrong_fields": len(wrong),
            "wrong_without_confidence": sum(f.confidence is None for f in wrong),
            "auroc": _auroc(scored), "bands": bands, "review_curve": curve}


def _auroc(fields: list[FieldScore]) -> float | None:
    """The chance that a correct field has higher confidence than a wrong one (ties count
    half): 0.5 is no better than chance, 1.0 separates them perfectly."""
    right = [f.confidence for f in fields if f.correct]
    bad = [f.confidence for f in fields if not f.correct]
    if not right or not bad:
        return None
    wins = sum((r > b) + 0.5 * (r == b) for r in right for b in bad)
    return round(wins / (len(right) * len(bad)), 4)


# --- the regression gate ---------------------------------------------------------------

def regressions(now: dict, base: dict, max_drop: float = 0.005) -> list[str]:
    """What got worse than the baseline summary; empty when nothing did."""
    out = []
    for key in ("accuracy", "exact_accuracy", "value_accuracy"):
        a, b = now.get(key), base.get(key)
        if a is not None and b is not None and a < b - max_drop:
            out.append(f"{key} fell from {b:.2%} to {a:.2%}")

    def worse(label: str, a: int, b: int, higher_is_better: bool = True) -> None:
        if (a < b) if higher_is_better else (a > b):
            out.append(f"{label}: {b} -> {a}")

    worse("documents fully correct", now["documents_perfect"], base["documents_perfect"])
    worse("printed mistakes caught", now["rules"]["caught"], base["rules"]["caught"])
    worse("documents with false rule alarms", now["rules"]["false_alarm_documents"],
          base["rules"]["false_alarm_documents"], higher_is_better=False)
    worse("wrong fields sent to review", now["review"]["wrong_flagged"],
          base["review"]["wrong_flagged"])
    worse("documents that failed", now["documents_failed"], base["documents_failed"],
          higher_is_better=False)
    return out


# --- report ----------------------------------------------------------------------------

def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.1%}"


def _usd(x: float | None, places: int = 4) -> str:
    return "n/a" if x is None else f"${x:.{places}f}"


def _show(v: Any) -> str:
    return "—" if v is None else f"`{json.dumps(v, ensure_ascii=False)}`"


def _confidence_section(c: dict | None) -> list[str]:
    if not c or not c["fields"]:
        return []
    auroc = "n/a (no wrong fields)" if c["auroc"] is None else f"{c['auroc']:.2f}"
    out = ["## Confidence", "",
           f"Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): "
           f"**{auroc}**", "",
           "| Confidence | Fields | Correct |", "|---|---|---|"]
    for b in c["bands"]:
        if b["fields"]:
            out.append(f"| {b['band']} | {b['fields']} | {b['correct']} "
                       f"({b['correct'] / b['fields']:.0%}) |")
    out += ["", f"Review queue at each threshold ({c['wrong_fields']} wrong fields in all"
            + (f"; {c['wrong_without_confidence']} of them are rows missing from the answer, "
               "which no field score can flag" if c["wrong_without_confidence"] else "")
            + "):", "",
            "| Review fields below | Fields to review | Wrong fields caught |", "|---|---|---|"]
    for r in c["review_curve"]:
        out.append(f"| {r['review_below']} | {r['fields_reviewed']} of {c['fields']} | "
                   f"{r['wrong_caught']} of {c['wrong_fields']} |")
    return out + [""]


def report(summary: dict, docs: list[DocScore], title: str = "fieldwise eval") -> str:
    s, o, r, ru = summary, summary["outcomes"], summary["review"], summary["rules"]
    lines = [f"# {title}", "",
             "| Metric | Result |", "|---|---|",
             f"| Documents | {s['documents']} ({s['cost']['pages']} pages) |",
             f"| Fields correct | **{_pct(s['accuracy'])}** "
             f"({o['exact'] + o['match'] + o['empty']}/{s['fields']}) |",
             f"| Fields exactly as in the key | {_pct(s['exact_accuracy'])} |",
             f"| Fields the document has, found correctly | {_pct(s['value_accuracy'])} |",
             f"| Documents fully correct | {s['documents_perfect']}/{s['documents']} |"]
    if ru["documents_with_printed_errors"]:
        lines.append(f"| Printed mistakes flagged by the right rule | "
                     f"{ru['caught']}/{ru['documents_with_printed_errors']} |")
    lines += [f"| Documents with a false rule alarm | {ru['false_alarm_documents']} |",
              f"| Wrong fields sent to review | {r['wrong_flagged']}/{r['wrong_fields']} |",
              f"| Review queue | {r['flagged']} fields, {r['flagged_correct']} of them read "
              "correctly (a failed rule queues all its fields, even when the document is "
              "what is wrong) |",
              f"| Repairs accepted | {s['repair']['accepted']} |",
              f"| Cost | {_usd(s['cost']['total_usd'])} total, "
              f"{_usd(s['cost']['per_document_usd'])} per document, "
              f"{_usd(s['cost']['per_page_usd'])} per page |",
              f"| Latency | {s['latency']['mean_s']}s mean, {s['latency']['p95_s']}s p95 |",
              f"| Model calls | {s['repair']['calls']} |", "",
              "Outcomes: " + ", ".join(f"{k} {v}" for k, v in o.items()), ""]
    lines += _confidence_section(s.get("confidence"))
    lines += ["## By field", "", "| Field | Correct | Exact |", "|---|---|---|"]
    for name, f in s["per_field"].items():
        lines.append(f"| {name} | {f['correct']}/{f['n']} | {f['exact']}/{f['n']} |")

    lines += ["", "## By document", "",
              "| Document | Correct | Rules failed | Cost | Time |", "|---|---|---|---|---|"]
    for d in docs:
        rules = ", ".join(d.violations) or "—"
        if d.expected_violations:
            rules += " (expected)" if d.caught and not d.false_alarms else " (NOT as expected)"
        status = f"failed: {d.error}" if d.error else f"{d.correct}/{len(d.fields)}"
        lines.append(f"| {d.case} | {status} | {rules} | {_usd(d.cost, 5)} | "
                     f"{d.seconds:.1f}s |")

    misses = [(d.case, f) for d in docs for f in d.fields if f.outcome != "exact"
              and f.outcome != "empty"]
    if misses:
        lines += ["", "## Everything not exactly right", "",
                  "| Document | Field | Outcome | Key | Extracted | In review |",
                  "|---|---|---|---|---|---|"]
        for case, f in misses:
            lines.append(f"| {case} | {f.path} | {f.outcome} | {_show(f.truth)} | "
                         f"{_show(f.value)} | {'yes' if f.flagged else 'no'} |")
    return "\n".join(lines) + "\n"


# --- finding test cases ----------------------------------------------------------------

DOC_SUFFIXES = (".pdf", ".txt", ".md", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp")


def find_cases(paths: list[str | Path]) -> list[tuple[str, Path, Path]]:
    """(case id, document, answer key) for each document that has a .json key beside it."""
    cases = []
    for raw in paths:
        p = Path(raw)
        docs = sorted(x for x in p.iterdir() if x.suffix.lower() in DOC_SUFFIXES) \
            if p.is_dir() else [p]
        for doc in docs:
            key = doc.with_suffix(".json")
            if not key.is_file():
                if p.is_dir():
                    continue
                raise FileNotFoundError(f"no answer key for {doc} (expected {key.name})")
            cases.append((f"{doc.parent.name}/{doc.stem}", doc, key))
    if not cases:
        raise FileNotFoundError("no documents with answer keys found in "
                                + ", ".join(str(p) for p in paths))
    return cases
