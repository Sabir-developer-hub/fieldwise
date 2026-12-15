"""Milestone 5: confidence scores, calibration, and the review page."""

import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from fieldwise import cli, evals
from fieldwise.confidence import REVIEW_BELOW, ocr_damage, score
from fieldwise.document import Document
from fieldwise.extract import extract
from fieldwise.providers.fake import FakeProvider, evidence
from fieldwise.review import (
    ReviewError,
    coerce,
    corrected,
    load_results,
    make_handler,
    set_path,
)
from fieldwise.schema import Field, load_schema

INVOICE = load_schema("invoice")
TEXT = Document("a.pdf", ["x"])
OCR = Document("a.pdf", ["x"], route="ocr")


def field(value, status="ok", t="string", required=False, match=None):
    f = Field("x", t, None, value, 1, "q", required)
    f.status, f.match = status, match
    return f


@pytest.mark.parametrize("value, why", [
    ("RavenwoodAnalytics", "words run together"),
    ("Toner cartridge,black", "no space after a comma"),
    ("Meridian Lab.Equipment", "no space after a full stop"),
    ("70565Stuttgart", "a number run into a word"),
    ("Stock image licence,lot6", "no space after a comma"),
    ("Design hours lot2", "letters and digits run together"),
    ("box of100", None),  # a miss: too few letters to tell from a code
    ("KESTRELOFFICESUPPLY", "a long run of capitals with no spaces"),
    ("Ravenwood Analytics", None),
    ("Quartzline Software Inc.", None),
    ("TI/2026/563", None),
    ("Unit 9, Harbour Park", None),
    ("St. Louis", None),
])
def test_ocr_damage(value, why):
    assert ocr_damage(value) == why


def test_confidence_signals():
    assert score(field("Acme"), TEXT) == (1.0, "")
    assert score(field(None, "empty"), TEXT)[0] == 0.9
    assert score(field(None, "empty", required=True), TEXT)[0] == 0.0
    assert score(field("Acme", "quote_not_found"), TEXT)[0] == 0.2
    assert score(field("Acme", "fuzzy", match=0.9), OCR)[0] == 0.68
    assert score(field(5.0, t="number"), TEXT, in_failed_rule=True)[0] == 0.5
    # a rule the document itself breaks says nothing about the reading
    assert score(field(5.0, t="number"), TEXT, True, rule_as_printed=True)[0] == 1.0
    # OCR damage only counts where the text came from OCR
    assert score(field("RavenwoodAnalytics"), TEXT)[0] == 1.0
    c, why = score(field("RavenwoodAnalytics"), OCR)
    assert c == 0.5 < REVIEW_BELOW and "words run together" in why


def test_extraction_queues_low_confidence_fields():
    doc = Document("s.pdf", ["Invoice KE-1\nCustomer:RavenwoodAnalytics\nTotal 9.50"],
                   route="ocr")
    answer = {"invoice_number": evidence("KE-1", "Invoice KE-1"),
              "customer_name": evidence("RavenwoodAnalytics", "Customer:RavenwoodAnalytics"),
              "total": evidence(9.5, "Total 9.50")}
    x = extract(doc, INVOICE, FakeProvider([answer]), repairs=0)
    by = {f.path: f for f in x.fields}
    assert by["customer_name"].status == "ok"  # grounding can't see it...
    assert by["customer_name"].confidence == 0.5  # ...confidence can
    assert "customer_name" in [f.path for f in x.needs_review]
    assert "invoice_number" not in [f.path for f in x.needs_review]
    saved = {f["path"]: f for f in x.to_json()["fields"]}
    assert saved["customer_name"]["why"].startswith("looks like OCR damage")


def _fs(outcome, confidence):
    return evals.FieldScore("p", outcome, "t", "v", confidence=confidence)


def test_calibration():
    fields = [_fs("exact", 1.0), _fs("exact", 1.0), _fs("wrong", 0.5), _fs("exact", 0.5),
              _fs("missed", None)]
    c = evals.calibration(fields)
    assert c["fields"] == 4 and c["wrong_fields"] == 2 and c["wrong_without_confidence"] == 1
    assert c["auroc"] == 0.8333  # 3 right x 1 wrong: two wins and a tie, (2 + 0.5) / 3
    curve = {r["review_below"]: r for r in c["review_curve"]}
    assert curve[0.7] == {"review_below": 0.7, "fields_reviewed": 2, "wrong_caught": 1}
    bands = {b["band"]: b for b in c["bands"]}
    assert bands["1.0"] == {"band": "1.0", "fields": 2, "correct": 2}
    assert evals.calibration([_fs("exact", 1.0)])["auroc"] is None
    md = "\n".join(evals._confidence_section(c))
    assert "AUROC" in md and "1 of them are rows missing" in md


# --- the review page -------------------------------------------------------------------

def test_coerce_and_set_path():
    assert coerce("1,234.50", "number") == 1234.5
    assert coerce("", "number") is None
    assert coerce("yes", "boolean") is True
    with pytest.raises(ReviewError):
        coerce("twelve", "number")
    data = {"total": 1.0}
    set_path(data, "line_items[1].amount", 5.0)
    assert data["line_items"] == [None, {"amount": 5.0}]
    set_path(data, "total", 2.0)
    assert data["total"] == 2.0


def test_corrected_reports_what_changed():
    data = {"customer_name": "RavenwoodAnalytics", "total": 9.5,
            "line_items": [{"amount": 9.5, "description": "Tea"}]}
    out, changed = corrected(INVOICE, data, {"customer_name": "Ravenwood Analytics",
                                             "total": "9.50",
                                             "line_items[0].amount": "9.5"})
    assert changed == ["customer_name"]
    assert out["customer_name"] == "Ravenwood Analytics" and data["customer_name"] != \
        out["customer_name"]  # the original result is untouched


def _results(tmp_path):
    doc = tmp_path / "docs" / "inv.txt"
    doc.parent.mkdir()
    doc.write_text("Invoice KE-1\nCustomer:RavenwoodAnalytics\nTotal 9.50", encoding="utf-8")
    answer = {"invoice_number": evidence("KE-1", "Invoice KE-1"),
              "customer_name": evidence("Ravenwood Analytics", "Customer: Ravenwood X"),
              "total": evidence(9.5, "Total 9.50")}
    out = tmp_path / "results"
    fake = FakeProvider([answer, answer])
    return doc, out, fake


def test_review_server_saves_an_answer_key_that_eval_can_use(tmp_path, monkeypatch):
    doc, out, fake = _results(tmp_path)
    monkeypatch.setattr(cli, "get_provider", lambda name, model=None: fake)
    assert cli.main(["extract", str(doc), "--out", str(out), "--repairs", "0"]) == 0
    items = load_results(out)
    assert items[0]["source"] == doc

    save_to = tmp_path / "reviewed"
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(items, INVOICE, save_to))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        page = urllib.request.urlopen(base + "/").read().decode()
        assert "fieldwise review" in page
        docs = json.loads(urllib.request.urlopen(base + "/api/docs").read())
        assert "customer_name" in docs[0]["review"]  # its quote is not on the page
        assert "total" not in docs[0]["review"]
        one = json.loads(urllib.request.urlopen(base + "/api/doc/0").read())
        assert {f["path"] for f in one["fields"]} >= {"customer_name", "total"}
        body = json.dumps({"edits": {"customer_name": "Ravenwood Analytics Ltd"}}).encode()
        req = urllib.request.Request(base + "/api/doc/0", body,
                                     {"Content-Type": "application/json"})
        saved = json.loads(urllib.request.urlopen(req).read())
        assert saved["changed"] == ["customer_name"]
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(base + "/api/doc/7")
    finally:
        server.shutdown()

    key = json.loads((save_to / "inv.json").read_text(encoding="utf-8"))
    assert key["customer_name"] == "Ravenwood Analytics Ltd" and key["total"] == 9.5
    assert key["_reviewed"]["changed"] == ["customer_name"]
    assert (save_to / "inv.txt").read_text(encoding="utf-8").startswith("Invoice KE-1")
    # the reviewed folder is now an eval set
    assert [c for c, _, _ in evals.find_cases([save_to])] == ["reviewed/inv"]


def test_review_needs_results(tmp_path):
    with pytest.raises(ReviewError, match="no extraction results"):
        load_results(tmp_path)
