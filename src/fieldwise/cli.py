"""fieldwise command line."""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from fieldwise.document import ROUTES, Document, DocumentError, load_document
from fieldwise.export import ExportError
from fieldwise.extract import Extraction, ExtractionError, extract
from fieldwise.providers import PROVIDERS, get_provider
from fieldwise.providers.replay import ReplayError
from fieldwise.review import ReviewError
from fieldwise.schema import SchemaError, builtin_names, load_schema

MARK = {"ok": "ok", "fuzzy": "~~", "empty": "--", "no_quote": "??", "quote_not_found": "XX",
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
    lines = [x.document if x.route == "text" else f"{x.document} (route: {x.route})"]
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
    fuzzy = sum(f.status == "fuzzy" for f in x.fields)
    approx = f" ({fuzzy} approximately, via OCR)" if fuzzy else ""
    lines.append(f"  {len(x.filled)} fields filled, {x.grounded} grounded in the document{approx}, "
                 f"{len(x.needs_review)} to review | {x.model}, {x.calls} call(s), "
                 f"{x.usage.total:,} tokens, {cost}, {x.seconds:.1f}s")
    return "\n".join(lines)


def cmd_extract(args) -> int:
    schema = load_schema(args.schema)
    docs = [(path, load_document(path, args.route)) for path in args.files]  # fail fast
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
                json.dumps({**x.to_json(), "source": str(path)}, indent=2, ensure_ascii=False)
                + "\n", encoding="utf-8")
    print(json.dumps(results[0] if len(results) == 1 else results, indent=2, ensure_ascii=False))
    return 0


def cmd_eval(args) -> int:
    from fieldwise import evals

    schema = load_schema(args.schema)
    cases = evals.find_cases(args.paths)[: args.limit or None]
    replay = Path(args.replay) if args.replay else None
    out = Path(args.out) if args.out else None
    recorded = {}
    if replay:
        scores = replay / "scores.json"
        recorded = json.loads(scores.read_text(encoding="utf-8")).get("run", {}) \
            if scores.is_file() else {}
        provider = None
    else:
        provider = get_provider(args.provider, args.model)
    repairs = args.repairs if args.repairs is not None else recorded.get("repairs", 1)
    route = args.route or recorded.get("route", "auto")

    docs = []
    for case, doc_path, key_path in cases:
        truth = json.loads(key_path.read_text(encoding="utf-8"))
        saved = out / "results" / f"{case}.json" if out else None
        if saved and saved.is_file() and not args.fresh and not replay:
            result = json.loads(saved.read_text(encoding="utf-8"))  # resume an interrupted run
        else:
            result = _run_case(case, doc_path, schema, repairs, route, provider, replay, out)
            if saved:
                saved.parent.mkdir(parents=True, exist_ok=True)
                saved.write_text(json.dumps(result, indent=1, ensure_ascii=False) + "\n",
                                 encoding="utf-8")
        d = (evals.score_failure(case, schema, truth, result["error"]) if result.get("error")
             else evals.score_result(case, schema, result, truth))
        docs.append(d)
        rules = ", ".join(d.violations) or "none"
        status = f"FAILED ({d.error})" if d.error else f"{d.correct}/{len(d.fields)} correct"
        cost = f"${d.cost:.5f}" if d.cost is not None else "cost unknown"
        print(f"  {case}: {status}, rules failed: {rules}, {cost}, {d.seconds:.1f}s",
              file=sys.stderr)

    summary = evals.summarize(docs)
    run = {"schema": args.schema,
           "provider": recorded.get("provider", "replay") if replay else args.provider,
           "model": recorded.get("model", "replay") if replay else provider.model,
           "repairs": repairs, "route": route, "documents": [c for c, _, _ in cases],
           "date": recorded.get("date") if replay else date.today().isoformat()}
    title = f"fieldwise eval: {run['model']}, {len(docs)} documents"
    text = evals.report(summary, docs, title)
    print(text.split("\n## By field")[0].rstrip())
    if out:
        out.mkdir(parents=True, exist_ok=True)
        (out / "scores.json").write_text(json.dumps({"run": run, "summary": summary}, indent=2)
                                         + "\n", encoding="utf-8")
        (out / "report.md").write_text(text, encoding="utf-8")
        print(f"\nwrote {out / 'report.md'} and {out / 'scores.json'}", file=sys.stderr)

    failures = []
    if args.min_accuracy is not None and (summary["accuracy"] or 0) < args.min_accuracy:
        failures.append(f"accuracy {summary['accuracy']:.2%} is below the minimum "
                        f"{args.min_accuracy:.2%}")
    if args.baseline:
        base = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
        failures += evals.regressions(summary, base.get("summary", base), args.max_drop)
    if failures:
        print("\nREGRESSION:\n" + "\n".join(f"  - {f}" for f in failures), file=sys.stderr)
        return 3
    if args.baseline or args.min_accuracy is not None:
        print("\nno regression against the baseline", file=sys.stderr)
    return 0


def _run_case(case, doc_path, schema, repairs, route, provider, replay, out) -> dict:
    from fieldwise.providers.replay import ReplayProvider

    if replay:
        path = replay / "results" / f"{case}.json"
        if not path.is_file():
            raise FileNotFoundError(f"no recorded result for {case} in {replay}")
        rec = json.loads(path.read_text(encoding="utf-8"))
        if rec.get("error") and not rec.get("recording"):
            return rec  # it failed live too; nothing to replay
        provider = ReplayProvider(rec.get("recording", []), case)
        given = rec.get("input") or {}
        if given.get("pages") is not None:  # recorded OCR text: replay needs no OCR
            doc = Document(doc_path.name, given["pages"], [], given["route"])
            return extract(doc, schema, provider, repairs=repairs).to_json()
    try:
        doc = load_document(doc_path, route)
        return extract(doc, schema, provider, repairs=repairs).to_json()
    except ExtractionError as e:
        return {"document": doc_path.name, "error": str(e)}
    except Exception:
        if out and not replay:
            print(f"  stopped at {case}: finished documents are saved in {out}; run the same "
                  "command again to continue", file=sys.stderr)
        raise


def cmd_review(args) -> int:
    from fieldwise.review import serve

    serve(Path(args.results), load_schema(args.schema), Path(args.save_to),
          Path(args.docs) if args.docs else None, args.port, not args.no_browser)
    return 0


def cmd_export(args) -> int:
    from fieldwise.export import export, load_results

    written = export(load_results(Path(args.results)), load_schema(args.schema), Path(args.out))
    print("wrote " + ", ".join(str(p) for p in written), file=sys.stderr)
    return 0


def cmd_serve(args) -> int:
    from fieldwise.service import serve

    serve(args.host, args.port, args.data, args.workers)
    return 0


def cmd_generate(args) -> int:
    from fieldwise.synth import generate

    paths = generate(Path(args.out), args.count, args.seed, args.errors, args.look)
    kind = {"pdf": "digital PDFs", "scan": "scanned PDFs", "photo": "photos"}[args.look]
    print(f"wrote {len(paths)} invoices ({kind} + answer-key JSON) to {args.out}",
          file=sys.stderr)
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
    ex.add_argument("--route", choices=ROUTES, default="auto",
                    help="what the model sees: text layer, OCR text, page images, or "
                    "images + OCR (default auto: text if the PDF has it, else vision)")
    ex.add_argument("--repairs", type=int, default=1,
                    help="repair rounds when checks fail (default 1; 0 turns repair off)")

    ev = sub.add_parser("eval", help="score extraction against answer keys")
    ev.add_argument("paths", nargs="+",
                    help="folders of documents with .json answer keys beside them, or files")
    ev.add_argument("--schema", default="invoice")
    ev.add_argument("--provider", default=os.environ.get("FIELDWISE_PROVIDER", "gemini"),
                    choices=PROVIDERS)
    ev.add_argument("--model")
    ev.add_argument("--repairs", type=int, help="repair rounds (default 1)")
    ev.add_argument("--route", choices=ROUTES, help="as for extract (default auto)")
    ev.add_argument("--out", help="save results, scores.json and report.md here; "
                    "re-running resumes")
    ev.add_argument("--fresh", action="store_true", help="with --out: redo saved documents")
    ev.add_argument("--replay", help="re-check a saved run's recorded model replies "
                    "instead of calling a model (no API key needed)")
    ev.add_argument("--baseline", help="scores.json to compare with; exit 3 if worse")
    ev.add_argument("--max-drop", type=float, default=0.005,
                    help="accuracy drop allowed against the baseline (default 0.005)")
    ev.add_argument("--min-accuracy", type=float, help="exit 3 if field accuracy is lower")
    ev.add_argument("--limit", type=int, help="only the first N documents")

    rv = sub.add_parser("review", help="check low-confidence fields in a local web page; "
                        "corrections become answer keys")
    rv.add_argument("results", help="folder written by `extract --out` (or `eval --out`)")
    rv.add_argument("--save-to", default="reviewed",
                    help="where corrected answer keys (and document copies) go")
    rv.add_argument("--docs", help="folder holding the documents, if they have moved")
    rv.add_argument("--schema", default="invoice")
    rv.add_argument("--port", type=int, default=8765)
    rv.add_argument("--no-browser", action="store_true", help="don't open a browser")

    xp = sub.add_parser("export", help="results to Excel (.xlsx) or CSV tables")
    xp.add_argument("results", help="folder written by `extract --out`, or a job's results")
    xp.add_argument("--out", required=True, help="a .xlsx file, or a .csv (one file per table)")
    xp.add_argument("--schema", default="invoice")

    sv = sub.add_parser("serve", help="run the HTTP service (batch API and upload page)")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    sv.add_argument("--data", default="fieldwise-data", help="where jobs are saved")
    sv.add_argument("--workers", type=int, default=2, help="jobs processed at once")

    gen = sub.add_parser("generate", help="make synthetic invoices with answer keys")
    gen.add_argument("--out", required=True)
    gen.add_argument("--count", type=int, default=10)
    gen.add_argument("--seed", type=int, default=1)
    gen.add_argument("--errors", type=float, default=0.0,
                     help="fraction of invoices (0-1) whose printed numbers do not add up")
    gen.add_argument("--look", choices=("pdf", "scan", "photo"), default="pdf",
                     help="digital PDF, scanned image-only PDF, or phone photo")

    sc = sub.add_parser("schema", help="list built-in schemas or print one")
    sc.add_argument("name", nargs="?")

    args = ap.parse_args(argv)
    handler = {"extract": cmd_extract, "eval": cmd_eval, "review": cmd_review,
               "export": cmd_export, "serve": cmd_serve, "generate": cmd_generate,
               "schema": cmd_schema}[args.cmd]
    try:
        return handler(args)
    except (SchemaError, DocumentError, ExtractionError, ReplayError, ReviewError,
            ExportError, FileNotFoundError) as e:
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
