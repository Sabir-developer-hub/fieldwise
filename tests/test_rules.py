"""Milestone 2: business rules and the targeted repair round."""

import json

import pytest

from fieldwise import cli
from fieldwise.document import Document
from fieldwise.extract import extract
from fieldwise.providers.fake import FakeProvider, evidence
from fieldwise.rules import resolve, run_rules
from fieldwise.schema import SchemaError, check_schema, load_schema

INVOICE = load_schema("invoice")


def data(**over):
    base = {"invoice_date": "2026-03-01", "due_date": "2026-03-31",
            "line_items": [{"quantity": 2.0, "unit_price": 10.0, "amount": 20.0},
                           {"quantity": 1.5, "unit_price": 53.31, "amount": 79.97}],
            "subtotal": 99.97, "discount": None, "tax": 20.0, "total": 119.97}
    return {**base, **over}


def names(violations):
    return [v.rule for v in violations]


# --- rules -----------------------------------------------------------------------------

def test_consistent_invoice_passes_all_rules():
    checked, bad = run_rules(INVOICE, data())
    assert (checked, bad) == (5, [])  # 2 sums + 2 rows + 1 date order


def test_each_rule_catches_its_error():
    _, bad = run_rules(INVOICE, data(subtotal=109.97, total=129.97))
    assert names(bad) == ["line items add up to the subtotal"]
    assert "add up to 99.97 but subtotal is 109.97" in bad[0].message
    assert bad[0].paths == ["line_items[0].amount", "line_items[1].amount", "subtotal"]

    _, bad = run_rules(INVOICE, data(total=100.0))
    assert names(bad) == ["subtotal - discount + tax = total"]

    rows = [{"quantity": 2.0, "unit_price": 10.0, "amount": 25.0},
            {"quantity": 1.5, "unit_price": 53.31, "amount": 79.97}]
    _, bad = run_rules(INVOICE, data(line_items=rows, subtotal=104.97, total=124.97))
    assert names(bad) == ["quantity x unit price = amount"]
    assert bad[0].paths[0] == "line_items[0].quantity"

    _, bad = run_rules(INVOICE, data(due_date="2026-02-01"))
    assert names(bad) == ["due date is not before the invoice date"]


def test_discount_is_subtracted():
    checked, bad = run_rules(INVOICE, data(discount=9.97, tax=18.0, total=108.0))
    assert bad == [] and checked == 5


def test_missing_values_never_cause_false_alarms():
    checked, bad = run_rules(INVOICE, data(tax=None, total=99.97, due_date=None,
                                           line_items=[{"quantity": None, "unit_price": 10.0,
                                                        "amount": 99.97}]))
    assert bad == [] and checked == 2  # both sums; the row and the dates are skipped
    checked, bad = run_rules(INVOICE, {"line_items": [], "total": None})
    assert (checked, bad) == (0, [])


def test_resolve_expands_lists():
    d = {"a": [{"b": 1}, {"b": 2}], "c": {"d": 3}}
    assert resolve(d, "a[].b") == [("a[0].b", 1), ("a[1].b", 2)]
    assert resolve(d, "c.d") == [("c.d", 3)]
    assert resolve(d, "x[].b") == []


def schema_with(rule):
    return {"type": "object", "rules": [rule], "properties": {
        "n": {"type": "number"}, "s": {"type": "string"}, "d": {"type": "string", "format": "date"},
        "rows": {"type": "array", "items": {"type": "object", "properties": {
            "a": {"type": "number"}, "b": {"type": "number"}}}}}}


@pytest.mark.parametrize("rule, msg", [
    ({"sum": ["n"], "equals": "s"}, "not a number field"),
    ({"sum": ["nope"], "equals": "n"}, "not a number field"),
    ({"sum": ["rows[].a"], "equals": "rows[].b"}, "single field"),
    ({"sum": ["n"], "equals": "n", "row": "rows"}, "exactly one"),
    ({"sum": ["n"], "equals": "n", "colour": "red"}, "unsupported keys"),
    ({"row": "n", "product": ["a", "b"], "equals": "a"}, "not a list of objects"),
    ({"row": "rows", "product": ["a"], "equals": "b"}, r"2\+ fields"),
    ({"date_order": ["d", "n"]}, "not a date field"),
])
def test_bad_rules_are_rejected_when_the_schema_loads(rule, msg):
    with pytest.raises(SchemaError, match=msg):
        check_schema(schema_with(rule))


def test_rules_only_allowed_at_the_top():
    bad = {"type": "object", "properties": {"o": {"type": "object", "rules": [],
                                                  "properties": {"x": {"type": "number"}}}}}
    with pytest.raises(SchemaError, match="unsupported keys"):
        check_schema(bad)


# --- repair ----------------------------------------------------------------------------

SCHEMA = {"type": "object", "rules": [
    {"name": "items add up", "sum": ["items[].amount"], "equals": "total"}],
    "properties": {"total": {"type": "number"}, "items": {"type": "array", "items": {
        "type": "object", "properties": {"amount": {"type": "number"}}}}}}
DOC = Document("d.txt", ["Coffee 12.00\nTea 8.00\nCake 5.50\nTotal 25.50\n"])


def answer(*amounts, total=25.5):
    quotes = {12.0: "Coffee 12.00", 8.0: "Tea 8.00", 5.5: "Cake 5.50", 3.0: "Cake 3.00"}
    return {"total": evidence(total, "Total 25.50"),
            "items": [{"amount": evidence(a, quotes[a])} for a in amounts]}


def test_repair_fixes_a_missed_row():
    p = FakeProvider([answer(12.0, 8.0), answer(12.0, 8.0, 5.5)])
    x = extract(DOC, SCHEMA, p)
    assert x.repaired and x.repairs == 1 and x.issues_before == 1 and x.violations == []
    assert len(x.data["items"]) == 3 and x.calls == 2
    repair_prompt = p.prompts[1]
    assert "the parts add up to 20.00 but total is 25.50" in repair_prompt
    assert "fields: items[0].amount, items[1].amount, total" in repair_prompt
    assert "never change a value just to make the arithmetic" in repair_prompt.replace("\n", " ")
    assert '"Coffee 12.00"' in repair_prompt  # the previous answer is shown


def test_invented_numbers_cannot_win_the_repair():
    # The "repair" makes the sum work by inventing a value that is not printed.
    p = FakeProvider([answer(12.0, 8.0), answer(12.0, 8.0, 3.0, total=23.0)])
    x = extract(DOC, SCHEMA, p)
    assert not x.repaired and x.repairs == 1
    assert [v.rule for v in x.violations] == ["items add up"]  # first answer kept, flagged
    assert x.violations[0].as_printed  # every value in it was verified against the page
    assert {f.path for f in x.needs_review} == {"items[0].amount", "items[1].amount", "total"}


def test_no_repair_when_everything_checks_out_or_when_disabled():
    x = extract(DOC, SCHEMA, FakeProvider([answer(12.0, 8.0, 5.5)]))
    assert (x.calls, x.repairs, x.issues_before) == (1, 0, 0)
    x = extract(DOC, SCHEMA, FakeProvider([answer(12.0, 8.0)]), repairs=0)
    assert (x.calls, x.repairs) == (1, 0) and len(x.violations) == 1


def test_violation_with_an_unverified_value_is_not_blamed_on_the_document():
    bad = answer(12.0, 8.0)
    bad["total"] = evidence(25.5, "Grand total 25.50")  # not on the page
    x = extract(DOC, SCHEMA, FakeProvider([bad]), repairs=0)
    assert not x.violations[0].as_printed


def test_repair_also_targets_ungrounded_fields():
    bad = answer(12.0, 8.0, 5.5)
    bad["items"][2]["amount"] = evidence(5.5, "Cake 5.50 (gluten free)")
    p = FakeProvider([bad, answer(12.0, 8.0, 5.5)])
    x = extract(DOC, SCHEMA, p)
    assert x.repaired and "items[2].amount = 5.5: quote is not in the document" in p.prompts[1]


def test_cli_shows_rules_and_repair(tmp_path, monkeypatch, capsys):
    (tmp_path / "d.txt").write_text(DOC.pages[0], encoding="utf-8")
    (tmp_path / "s.json").write_text(json.dumps(SCHEMA), encoding="utf-8")
    fake = FakeProvider([answer(12.0, 8.0), answer(12.0, 8.0, 5.5)])
    monkeypatch.setattr(cli, "get_provider", lambda name, model=None: fake)
    assert cli.main(["extract", str(tmp_path / "d.txt"), "--schema", str(tmp_path / "s.json"),
                     "--full"]) == 0
    out = capsys.readouterr()
    assert "rules: 1/1 passed" in out.err and "repair: 1 issue(s) found, 1 round(s), accepted" \
        in out.err
    full = json.loads(out.out)
    assert full["repair"] == {"rounds": 1, "accepted": True, "issues_before": 1,
                              "issues_after": 0,
                              "first_data": {"total": 25.5, "items": [{"amount": 12.0},
                                                                      {"amount": 8.0}]}}


# --- invoices with printed mistakes ----------------------------------------------------

def test_printed_mistakes_break_exactly_the_matching_rule(tmp_path):
    from fieldwise.synth import generate

    expected = {"line_math": "quantity x unit price = amount",
                "subtotal_sum": "line items add up to the subtotal",
                "total_typo": "subtotal - discount + tax = total"}
    seen = set()
    for p in generate(tmp_path, 30, seed=11, errors=0.5):
        key = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
        error = key.pop("_printed_error", None)
        _, bad = run_rules(INVOICE, key)
        assert names(bad) == ([expected[error]] if error else []), (p.name, error)
        seen.add(error)
    assert seen == {None, *expected}
