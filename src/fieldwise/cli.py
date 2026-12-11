"""fieldwise command line."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from fieldwise.document import DocumentError, load_document
from fieldwise.extract import Extraction, ExtractionError, extract
from fieldwise.providers import PROVIDERS, get_provider
from fieldwise.schema import SchemaError, builtin_names, load_schema

MARK = {"ok": "ok", "empty": "--", "no_quote": "??", "quote_not_found": "XX",
        "value_not_in_quote": "XX"}


def load_dotenv(path: str | Path = ".env") -> None:
    """Load KEY=VALUE lines from a .env file into os.environ (existing values win)."""
    p = Path(path)
    if not p.is_file():
        return
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def summary(x: Extraction) -> str:
    lines = [f"{x.document}"]
    width = max((len(f.path) for f in x.fields), default=10)
    for f in x.fields:
        shown = "" if f.value is None else json.dumps(f.value, ensure_ascii=False)
        note = f"   <- {f.detail}" if f.status not in ("ok", "empty") and f.detail else ""
        lines.append(f"  [{MARK.get(f.status, '  ')}] {f.path:<{width}}  {shown}{note}")
    for p in x.problems:
        lines.append(f"  problem: {p}")
    for v in x.violations:
        why = ("every value is printed this way: the document itself may not add up"
               if v.as_printed else "check these fields")
        lines.append(f"  rule failed: {v.message}\n               ({why})")
    if x.rules_checked:
        lines.append(f"  rules: {x.rules_checked - len(x.violations)}/{x.rules_checked} passed")
    if x.repairs:
        outcome = "accepted" if x.repaired else "not better, first answer kept"
        lines.append(f"  repair: {x.issues_before} issue(s) found, {x.repairs} round(s), "
                     f"{outcome}")
    cost = f"${x.cost:.5f}" if x.cost is not None else "cost unknown"
    lines.append(f"  {len(x.filled)} fields filled, {x.grounded} grounded in the document, "
                 f"{len(x.needs_review)} to review | {x.model}, {x.calls} call(s), "
                 f"{x.usage.total:,} tokens, {cost}, {x.seconds:.1f}s")
    return "\n".join(lines)


def cmd_extract(args) -> int:
    schema = load_schema(args.schema)
    docs = [(path, load_document(path)) for path in args.files]  # bad input fails fast
    provider = get_provider(args.provider, args.model)
    out_dir = Path(args.out) if args.out else None
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for path, doc in docs:
        x = extract(doc, schema, provider, repairs=args.repairs)
        print(summary(x), file=sys.stderr)
        results.append(x.to_json() if args.full else x.data)
        if out_dir:
            (out_dir / (Path(path).stem + ".json")).write_text(
                json.dumps(x.to_json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(results[0] if len(results) == 1 else results, indent=2, ensure_ascii=False))
    return 0


def cmd_generate(args) -> int:
    from fieldwise.synth import generate

    paths = generate(Path(args.out), args.count, args.seed, args.errors)
    print(f"wrote {len(paths)} invoices (PDF + answer-key JSON) to {args.out}", file=sys.stderr)
    return 0


def cmd_schema(args) -> int:
    if args.name:
        print(json.dumps(load_schema(args.name), indent=2))
    else:
        print("built-in schemas: " + ", ".join(builtin_names()))
    return 0


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    load_dotenv()
    ap = argparse.ArgumentParser(prog="fieldwise",
                                 description="Extract checked, schema-shaped data from documents.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    ex = sub.add_parser("extract", help="extract fields from documents")
    ex.add_argument("files", nargs="+", help=".pdf, .txt or .md files")
    ex.add_argument("--schema", default="invoice", help="built-in name or a .json schema file")
    ex.add_argument("--provider", default=os.environ.get("FIELDWISE_PROVIDER", "gemini"),
                    choices=PROVIDERS)
    ex.add_argument("--model")
    ex.add_argument("--full", action="store_true",
                    help="print evidence and stats too, not just the data")
    ex.add_argument("--out", help="also write one full result JSON per document here")
    ex.add_argument("--repairs", type=int, default=1,
                    help="repair rounds when checks fail (default 1; 0 turns repair off)")

    gen = sub.add_parser("generate", help="make synthetic invoices with answer keys")
    gen.add_argument("--out", required=True)
    gen.add_argument("--count", type=int, default=10)
    gen.add_argument("--seed", type=int, default=1)
    gen.add_argument("--errors", type=float, default=0.0,
                     help="fraction of invoices (0-1) whose printed numbers do not add up")

    sc = sub.add_parser("schema", help="list built-in schemas or print one")
    sc.add_argument("name", nargs="?")

    args = ap.parse_args(argv)
    handler = {"extract": cmd_extract, "generate": cmd_generate, "schema": cmd_schema}[args.cmd]
    try:
        return handler(args)
    except (SchemaError, DocumentError, ExtractionError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    except Exception as e:  # provider/network errors: one readable line, not a traceback
        print(f"error: {type(e).__name__}: {str(e)[:300]}{_hint(str(e))}", file=sys.stderr)
        return 1


def _hint(msg: str) -> str:
    if "API key" in msg or "api_key" in msg or "401" in msg:
        return " (put your key in a .env file in this folder; see .env.example)"
    if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
        return " (rate limit or daily quota reached: wait, or use a paid key)"
    return ""


if __name__ == "__main__":
    raise SystemExit(main())
