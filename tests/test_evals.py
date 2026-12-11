"""Milestone 3: field-level scoring, recording and replay, and the regression gate."""

import json
import shutil
from pathlib import Path

import pytest
from test_core import _perfect

from fieldwise import cli, evals
from fieldwise.document import Document, load_document
from fieldwise.extract import extract
from fieldwise.providers.fake import FakeProvider, evidence
from fieldwise.providers.replay import ReplayError, ReplayProvider
from fieldwise.schema import load_schema
from fieldwise.synth import generate

INVOICE = load_schema("invoice")
ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "evals" / "runs" / "gemini-3.1-flash-lite"
EXAMPLES = [str(ROOT / "examples" / "invoices"), str(ROOT / "examples" / "invoices-with-errors")]


@pytest.mark.parametrize("value, truth, t, fmt, want", [
    ("INV-1", "INV-1", "string", None, "exact"),
    ("MERIDIAN LAB EQUIPMENT", "Meridian Lab Equipment", "string", None, "match"),
    ("Acme Ltd.", "Acme  Ltd", "string", None, "match"),
    ("Acme Group", "Acme Ltd", "string", None, "wrong"),
    (None, "Acme Ltd", "string", None, "missed"),
    ("Acme Ltd", None, "string", None, "invented"),
    (None, None, "number", None, "empty"),
    (1234.5, 1234.5, "number", None, "exact"),
    ("1,234.50", 1234.5, "number", None, "exact"),
    (1234.05, 1234.5, "number", None, "wrong"),
    ("twelve", 12.0, "number", None, "wrong"),
    ("2026-03-04", "2026-03-04", "string", "date", "exact"),
    ("4 March 2026", "2026-03-04", "string", "date", "match"),
    ("2026-04-03", "2026-03-04", "string", "date", "wrong"),
    (True, True, "boolean", None, "exact"),
    (1, True, "boolean", None, "wrong"),
])
def test_compare(value, truth, t, fmt, want):
    assert evals.compare(value, truth, t, fmt) == want


def test_rows_are_compared_in_order():
    truth = {"line_items": [{"description": "A", "amount": 1.0},
                            {"description": "B", "amount": 2.0}], "total": 3.0}
    skipped = {"line_items": [{"description": "A", "amount": 1.0}], "total": 3.0}
    scores = {f.path: f.outcome for f in evals.score_fields(INVOICE, skipped, truth)}
    assert scores["line_items[1].description"] == "missed"
    assert scores["line_items[1].amount"] == "missed"
    assert scores["line_items[1].quantity"] == "empty"
    extra = {"line_items": truth["line_items"] + [{"description": "C"}], "total": 3.0}
    scores = {f.path: f.outcome for f in evals.score_fields(INVOICE, extra, truth)}
    assert scores["line_items[2].description"] == "invented"
    assert scores["total"] == "exact"


def _doc(case, outcomes, expected=(), violations=(), flagged=()):
    fields = [evals.FieldScore(f"f{i}", o, "t", "v", i in flagged) for i, o in enumerate(outcomes)]
    return evals.DocScore(case, fields, list(expected), list(violations), cost=0.01,
                          seconds=2.0, pages=1, calls=1)


def test_summary_counts_review_rules_and_cost():
    docs = [_doc("a", ["exact", "match", "wrong"], flagged={2}),
            _doc("b", ["exact", "missed"], expected=["r1"], violations=["r1"], flagged={0}),
            _doc("c", ["exact"], violations=["r2"])]
    s = evals.summarize(docs)
    assert s["accuracy"] == round(4 / 6, 4) and s["exact_accuracy"] == 0.5
    assert s["documents_perfect"] == 1
    assert s["review"] == {"wrong_fields": 2, "wrong_flagged": 1, "flagged": 2,
                           "flagged_correct": 1}
    assert s["rules"] == {"documents_with_printed_errors": 1, "caught": 1,
                          "false_alarm_documents": 1}
    assert s["cost"]["per_page_usd"] == 0.01
    assert s["per_field"]["f0"] == {"n": 3, "correct": 3, "exact": 3}
    md = evals.report(s, docs)
    assert "| b | 1/2 | r1 (expected) |" in md
    assert "| a | f2 | wrong |" in md


def test_regressions():
    base = evals.summarize([_doc("a", ["exact", "exact"]), _doc("b", ["exact"], ["r"], ["r"])])
    assert evals.regressions(base, base) == []
    worse = evals.summarize([_doc("a", ["exact", "wrong"]), _doc("b", ["exact"], ["r"])])
    found = evals.regressions(worse, base)
    assert any("accuracy fell from 100.00% to 66.67%" in f for f in found)
    assert "printed mistakes caught: 1 -> 0" in found
    assert "documents fully correct: 2 -> 1" in found


def test_find_cases(tmp_path):
    (tmp_path / "a.txt").write_text("x", encoding="utf-8")
    (tmp_path / "a.json").write_text("{}", encoding="utf-8")
    (tmp_path / "no-key.txt").write_text("x", encoding="utf-8")
    assert [c for c, _, _ in evals.find_cases([tmp_path])] == [f"{tmp_path.name}/a"]
    with pytest.raises(FileNotFoundError, match="no answer key"):
        evals.find_cases([tmp_path / "no-key.txt"])
    (tmp_path / "empty").mkdir()
    with pytest.raises(FileNotFoundError, match="no documents"):
        evals.find_cases([tmp_path / "empty"])


def test_recording_replays_to_the_same_extraction():
    doc = Document("t.txt", ["Invoice No: INV-9\nTotal: 12.00"])
    answer = {"invoice_number": evidence("INV-9", "Invoice No: INV-9"),
              "total": evidence(12.0, "Total: 12.00")}
    live = extract(doc, INVOICE, FakeProvider(["not json", answer]), repairs=0)
    assert [r["data"] is None for r in live.recording] == [True, False]
    assert live.recording[0]["text"] == "not json"
    again = extract(doc, INVOICE, ReplayProvider(live.recording), repairs=0)
    assert again.to_json()["data"] == live.to_json()["data"]
    assert (again.calls, again.usage, again.seconds) == (2, live.usage, live.seconds)
    with pytest.raises(ReplayError, match="more model calls than were recorded"):
        extract(doc, INVOICE, ReplayProvider(live.recording[:1]), repairs=0)


def _fake_eval(tmp_path, monkeypatch, n=3):
    """A live-style eval of n synthetic invoices (one with a printed mistake), fake model."""
    data = tmp_path / "docs"
    paths = generate(data, n, seed=3, errors=0.4)  # #2 has one
    replies = []
    for p in paths:
        truth = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
        replies.append(_perfect(truth, INVOICE, load_document(p)))
        if truth.get("_expected_violations"):
            replies.append(replies[-1])  # the repair round re-reads and keeps it as printed
    fake = FakeProvider(replies)
    monkeypatch.setattr(cli, "get_provider", lambda name, model=None: fake)
    return data, tmp_path / "run"


def test_eval_cli_records_scores_and_gates(tmp_path, monkeypatch, capsys):
    data, run = _fake_eval(tmp_path, monkeypatch)
    assert cli.main(["eval", str(data), "--out", str(run), "--provider", "claude"]) == 0
    s = json.loads((run / "scores.json").read_text(encoding="utf-8"))
    assert s["summary"]["accuracy"] == 1.0 and s["summary"]["documents"] == 3
    assert s["summary"]["rules"]["caught"] == s["summary"]["rules"]["documents_with_printed_errors"]
    assert s["run"]["model"] == "fake" and s["run"]["repairs"] == 1
    assert "## By field" in (run / "report.md").read_text(encoding="utf-8")
    assert "Fields correct | **100.0%**" in capsys.readouterr().out

    # replay needs no provider at all, and reproduces the baseline exactly
    monkeypatch.setattr(cli, "get_provider", None)
    args = ["eval", str(data), "--replay", str(run), "--baseline", str(run / "scores.json")]
    assert cli.main(args) == 0
    assert "no regression" in capsys.readouterr().err

    # replies that put the vendor in the customer field (printed, so it passes grounding)
    # score worse, and the gate fails
    result = sorted((run / "results").rglob("*.json"))[0]
    saved = json.loads(result.read_text(encoding="utf-8"))
    for reply in saved["recording"]:
        reply["data"]["customer_name"] = reply["data"]["vendor_name"]
    result.write_text(json.dumps(saved), encoding="utf-8")
    assert cli.main(args) == 3
    err = capsys.readouterr().err
    assert "REGRESSION" in err and "accuracy fell" in err


def test_eval_resumes_from_saved_results(tmp_path, monkeypatch, capsys):
    data, run = _fake_eval(tmp_path, monkeypatch)
    assert cli.main(["eval", str(data), "--out", str(run), "--limit", "1"]) == 0
    first = sorted((run / "results").rglob("*.json"))
    assert len(first) == 1
    mtime = first[0].stat().st_mtime_ns
    assert cli.main(["eval", str(data), "--out", str(run)]) == 0  # the fake has replies left
    assert first[0].stat().st_mtime_ns == mtime  # not redone
    assert len(list((run / "results").rglob("*.json"))) == 3


def test_committed_run_replays_to_its_scores(tmp_path):
    """The CI gate: today's code, given the recorded model replies, scores the same."""
    copy = tmp_path / "run"
    shutil.copytree(RUN, copy)
    out = tmp_path / "again"
    assert cli.main(["eval", *EXAMPLES, "--replay", str(copy), "--out", str(out),
                     "--baseline", str(RUN / "scores.json")]) == 0
    now = json.loads((out / "scores.json").read_text(encoding="utf-8"))
    base = json.loads((RUN / "scores.json").read_text(encoding="utf-8"))
    assert now["summary"] == base["summary"]
