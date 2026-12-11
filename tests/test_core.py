"""Milestone 1: schemas, grounding, extraction, providers, synthetic invoices, CLI."""

import json
from types import SimpleNamespace

import pytest

from fieldwise import cli
from fieldwise.document import Document, DocumentError, load_document
from fieldwise.extract import ExtractionError, extract
from fieldwise.grounding import check_field, value_in_quote
from fieldwise.providers.fake import FakeProvider, evidence
from fieldwise.schema import (
    Field,
    SchemaError,
    check_schema,
    evidence_schema,
    load_schema,
    normalize,
    parse_number,
    unwrap,
)
from fieldwise.synth import LAYOUTS, generate

SMALL = {"type": "object", "required": ["total"], "properties": {
    "number": {"type": "string"},
    "date": {"type": "string", "format": "date"},
    "total": {"type": "number"},
    "items": {"type": "array", "items": {"type": "object", "properties": {
        "name": {"type": "string"}, "qty": {"type": "integer"}}}}}}

DOC = Document("bill.txt", [
    "ACME Ltd\n12 Elm Street\nLeeds LS1 4AB\nInvoice No: A-17\nDate: 14 Mar 2026\n",
    "2 x Widget\n1 x Gadget\nTotal due: GBP 1.234,50\n"])


def f(value, quote, t="string", fmt=None, page=1):
    return Field("x", t, fmt, value, page, quote)


# --- schemas ---------------------------------------------------------------------------

def test_builtin_invoice_schema_loads():
    s = load_schema("invoice")
    assert s["properties"]["line_items"]["type"] == "array"


@pytest.mark.parametrize("bad, msg", [
    ({"type": "array", "items": {"type": "string"}}, "top level"),
    ({"type": "object", "properties": {"a": {"type": "date"}}}, "unsupported type"),
    ({"type": "object", "properties": {"a": {"type": "number", "format": "date"}}}, "format"),
    ({"type": "object", "properties": {"a": {"type": "string", "enum": ["x"]}}},
     "unsupported keys"),
    ({"type": "object", "required": ["b"], "properties": {"a": {"type": "string"}}}, "required"),
    ({"type": "object", "properties": {"a b": {"type": "string"}}}, "identifiers"),
])
def test_schema_subset_is_enforced(bad, msg):
    with pytest.raises(SchemaError, match=msg):
        check_schema(bad)


def test_unknown_schema_name(tmp_path):
    with pytest.raises(SchemaError, match="unknown schema"):
        load_schema("passport")
    with pytest.raises(SchemaError, match="not found"):
        load_schema(str(tmp_path / "nope.json"))


def test_evidence_schema_wraps_every_scalar():
    e = evidence_schema(SMALL)
    leaf = e["properties"]["date"]
    assert leaf["required"] == ["value", "page", "quote"]
    assert leaf["properties"]["value"]["type"] == ["string", "null"]
    assert "YYYY-MM-DD" in leaf["properties"]["value"]["description"]
    item = e["properties"]["items"]["items"]["properties"]["qty"]
    assert item["properties"]["value"]["type"] == ["integer", "null"]


def test_unwrap_normalizes_and_flattens():
    answer = {"number": evidence("A-17"), "date": evidence("14 Mar 2026"),
              "total": evidence("1.234,50"),
              "items": [{"name": evidence("Widget"), "qty": evidence(2.0)},
                        {"name": evidence("Gadget"), "qty": evidence("1")}]}
    data, fields = unwrap(answer, SMALL)
    assert data == {"number": "A-17", "date": "2026-03-14", "total": 1234.5,
                    "items": [{"name": "Widget", "qty": 2}, {"name": "Gadget", "qty": 1}]}
    assert [x.path for x in fields][-2:] == ["items[1].name", "items[1].qty"]
    assert next(x for x in fields if x.path == "total").required


def test_unwrap_tolerates_bare_values_and_junk():
    data, fields = unwrap({"number": "A-17", "total": None, "items": "oops"}, SMALL)
    assert data == {"number": "A-17", "date": None, "total": None, "items": []}
    assert fields[0].quote is None


@pytest.mark.parametrize("text, want", [
    ("1,234.50", 1234.5), ("1.234,50", 1234.5), ("$ 12", 12.0), ("(40.00)", -40.0),
    ("EUR 9,5", 9.5), ("Rs. 12,000", 12000.0), ("-3.5", -3.5), ("n/a", None)])
def test_parse_number(text, want):
    assert parse_number(text) == want


def test_normalize_dates_only_when_unambiguous():
    assert normalize("March 4, 2026", "string", "date") == "2026-03-04"
    assert normalize("03/04/2026", "string", "date") == "03/04/2026"  # day/month unclear


# --- grounding -------------------------------------------------------------------------

def test_grounding_statuses():
    assert check_field(f("A-17", "Invoice No: A-17"), DOC).status == "ok"
    assert check_field(f(None, None), DOC).status == "empty"
    assert check_field(f("A-17", None), DOC).status == "no_quote"
    assert check_field(f("A-17", "Invoice Number A-17"), DOC).status == "quote_not_found"
    assert check_field(f("A-18", "Invoice No: A-17"), DOC).status == "value_not_in_quote"


def test_grounding_fixes_the_page_and_matches_across_lines():
    x = check_field(f(1234.5, "Total due: GBP 1.234,50", "number", page=1), DOC)
    assert (x.status, x.page) == ("ok", 2) and "page 2" in x.detail
    addr = f("12 Elm Street, Leeds LS1 4AB", "12 Elm Street, Leeds LS1 4AB")
    assert check_field(addr, DOC).status == "ok"


def test_value_in_quote_by_type():
    assert value_in_quote(f(1234.5, "", "number"), "Total: 1,234.50")
    assert not value_in_quote(f(1234.5, "", "number"), "Total: 1,243.50")
    assert value_in_quote(f("2026-03-14", "", "string", "date"), "Date: 14 Mar. 2026")
    assert value_in_quote(f("2026-01-02", "", "string", "date"), "on January 2nd, 2026")
    assert not value_in_quote(f("2026-03-15", "", "string", "date"), "Date: 14 Mar 2026")
    assert not value_in_quote(f("twelve", "", "number"), "12")  # wrong type never grounds


# --- extraction ------------------------------------------------------------------------

def test_extract_end_to_end_with_evidence():
    p = FakeProvider([{
        "number": evidence("A-17", "Invoice No: A-17"),
        "date": evidence("2026-03-14", "Date: 14 Mar 2026"),
        "total": evidence(1234.5, "Total due: GBP 1.234,50", page=2),
        "items": [
            {"name": evidence("Widget", "2 x Widget", 2), "qty": evidence(2, "2 x Widget", 2)},
            {"name": evidence("Gizmo", "1 x Gizmo", 2), "qty": evidence(1, "1 x Gizmo", 2)}],
    }])
    x = extract(DOC, SMALL, p, repairs=0)
    assert x.data["total"] == 1234.5 and x.calls == 1 and x.cost == 0.0
    assert "=== page 2 ===" in p.prompts[0]
    assert p.schemas[0]["properties"]["total"]["required"] == ["value", "page", "quote"]
    bad = [y.path for y in x.needs_review]
    assert bad == ["items[1].name", "items[1].qty"]  # invented row is caught
    assert x.grounded == 5 and x.to_json()["stats"]["fields_grounded"] == 5


def test_extract_reports_type_problems_and_missing_required():
    x = extract(DOC, SMALL, FakeProvider([{"number": evidence("A-17", "Invoice No: A-17"),
                                           "total": evidence(None)}]), repairs=0)
    assert x.problems == ["total: required value is missing"]
    assert [y.path for y in x.needs_review] == ["total"]


def test_extract_retries_bad_json_then_gives_up():
    p = FakeProvider(["not json", {"total": evidence(None)}])
    x = extract(DOC, SMALL, p, repairs=0)
    assert x.calls == 2 and "not a valid JSON object" in p.prompts[1]
    with pytest.raises(ExtractionError, match="2 attempts"):
        extract(DOC, SMALL, FakeProvider(["nope", "```json\n[1]\n```"]), repairs=0)


# --- documents and synthetic invoices --------------------------------------------------

def test_load_document_errors(tmp_path):
    (tmp_path / "a.docx").write_text("x")
    (tmp_path / "blank.txt").write_text("  \f ")
    with pytest.raises(DocumentError, match="unsupported"):
        load_document(tmp_path / "a.docx")
    with pytest.raises(DocumentError, match="no text layer"):
        load_document(tmp_path / "blank.txt")


def _truth_answer(value, doc: Document, t: str, fmt: str | None):
    """Evidence a perfect model would give: the first line (or run of lines) showing it."""
    if value is None:
        return evidence(None)
    for n, page in enumerate(doc.pages, 1):
        lines = page.splitlines()
        for size in (1, 2, 3, 4):
            for i in range(len(lines) - size + 1):
                quote = "\n".join(lines[i:i + size])
                if value_in_quote(Field("x", t, fmt, value, n, quote), quote):
                    return evidence(value, quote, n)
    raise AssertionError(f"{value!r} is not printed in {doc.name}")


def _perfect(truth, schema, doc):
    if schema["type"] == "object":
        return {k: _perfect(truth.get(k), s, doc) for k, s in schema["properties"].items()}
    if schema["type"] == "array":
        return [_perfect(t, schema["items"], doc) for t in truth]
    return _truth_answer(truth, doc, schema["type"], schema.get("format"))


def test_synthetic_invoices_are_fully_groundable(tmp_path):
    schema = load_schema("invoice")
    paths = generate(tmp_path, 12, seed=7)
    for p in paths:
        truth = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
        doc = load_document(p)
        x = extract(doc, schema, FakeProvider([_perfect(truth, schema, doc)]))
        assert x.data == truth, p.name
        assert not x.needs_review, [(y.path, y.status) for y in x.needs_review]
    assert len(paths) == 12 and len(LAYOUTS) == 4  # 12 invoices cover each layout 3 times


def test_generation_is_reproducible(tmp_path):
    a = generate(tmp_path / "a", 2, seed=3)
    b = generate(tmp_path / "b", 2, seed=3)
    assert [p.with_suffix(".json").read_text() for p in a] == \
        [p.with_suffix(".json").read_text() for p in b]


# --- providers (offline, against fake SDK clients) -------------------------------------

def test_claude_provider_forces_the_tool():
    from fieldwise.providers.claude import ClaudeProvider

    calls = []

    def create(**kw):
        calls.append(kw)
        return SimpleNamespace(
            model="claude-haiku-5-5",
            content=[SimpleNamespace(type="tool_use", input={"total": evidence(5)})],
            usage=SimpleNamespace(input_tokens=100, output_tokens=20, cache_read_input_tokens=0,
                                  cache_creation_input_tokens=None))

    c = ClaudeProvider(client=SimpleNamespace(messages=SimpleNamespace(create=create)))
    out = c.complete("sys", "doc", {"type": "object"})
    assert out.data == {"total": evidence(5)} and out.usage.input_tokens == 100
    assert calls[0]["tool_choice"] == {"type": "tool", "name": "record_extraction"}


def test_openai_provider_sends_json_schema():
    from fieldwise.providers.openai import OpenAIProvider

    calls = []

    def create(**kw):
        calls.append(kw)
        msg = SimpleNamespace(content='{"total": {"value": 5, "page": 1, "quote": "5"}}')
        return SimpleNamespace(
            model="gpt-5.4-mini", choices=[SimpleNamespace(message=msg)],
            usage=SimpleNamespace(prompt_tokens=50, completion_tokens=10,
                                  prompt_tokens_details=SimpleNamespace(cached_tokens=20)))

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    out = OpenAIProvider(client=client).complete("sys", "doc", {"type": "object"})
    assert out.data["total"]["value"] == 5
    assert (out.usage.input_tokens, out.usage.cache_read_tokens) == (30, 20)
    assert calls[0]["response_format"]["json_schema"]["schema"] == {"type": "object"}


def test_gemini_provider_uses_response_schema():
    pytest.importorskip("google.genai")
    from fieldwise.providers.gemini import GeminiProvider

    calls = []

    def generate_content(**kw):
        calls.append(kw)
        return SimpleNamespace(
            text='```json\n{"total": {"value": 5, "page": 1, "quote": "5"}}\n```',
            model_version="gemini-3.1-flash-lite",
            usage_metadata=SimpleNamespace(prompt_token_count=80, candidates_token_count=9,
                                           thoughts_token_count=None,
                                           cached_content_token_count=None))

    g = GeminiProvider(client=SimpleNamespace(models=SimpleNamespace(
        generate_content=generate_content)))
    out = g.complete("sys", "doc", {"type": "object"})
    assert out.data["total"]["value"] == 5 and out.usage.output_tokens == 9
    assert calls[0]["config"].response_mime_type == "application/json"


# --- CLI -------------------------------------------------------------------------------

def test_cli_generate_schema_and_extract(tmp_path, monkeypatch, capsys):
    assert cli.main(["generate", "--out", str(tmp_path), "--count", "1"]) == 0
    assert cli.main(["schema"]) == 0 and "invoice" in capsys.readouterr().out
    pdf = tmp_path / "invoice-001.pdf"
    truth = json.loads(pdf.with_suffix(".json").read_text(encoding="utf-8"))
    schema = load_schema("invoice")
    fake = FakeProvider([_perfect(truth, schema, load_document(pdf))])
    monkeypatch.setattr(cli, "get_provider", lambda name, model=None: fake)
    assert cli.main(["extract", str(pdf), "--out", str(tmp_path / "res")]) == 0
    out = capsys.readouterr()
    assert json.loads(out.out) == truth
    assert "grounded in the document, 0 to review" in out.err
    saved = json.loads((tmp_path / "res" / "invoice-001.json").read_text(encoding="utf-8"))
    assert saved["stats"]["fields_grounded"] == saved["stats"]["fields_filled"]


def test_cli_errors_are_one_line(tmp_path, capsys):
    assert cli.main(["extract", str(tmp_path / "missing.pdf")]) == 2
    assert "error: not a file" in capsys.readouterr().err
    assert cli.main(["extract", "x.pdf", "--schema", "passport"]) == 2
    assert "unknown schema" in capsys.readouterr().err
    assert "a .env file" in cli._hint("No API key was provided")
