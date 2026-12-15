"""Milestone 6: the HTTP service, batch jobs, and CSV/Excel export."""

import csv
import io
import json
import time

import pytest

from fieldwise import cli
from fieldwise.export import export, tables
from fieldwise.providers.fake import FakeProvider, evidence
from fieldwise.schema import load_schema

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from fieldwise.service import create_app  # noqa: E402

INVOICE = load_schema("invoice")
TEXT = "Invoice No: KE-1\nDate: 2026-03-01\nFrom: Acme Ltd\nTea 2 x 4.75 = 9.50\nTotal 9.50"


def answer(total=9.5, quote="Total 9.50"):
    return {"invoice_number": evidence("KE-1", "Invoice No: KE-1"),
            "invoice_date": evidence("2026-03-01", "Date: 2026-03-01"),
            "vendor_name": evidence("Acme Ltd", "From: Acme Ltd"),
            "line_items": [{"description": evidence("Tea", "Tea 2 x 4.75 = 9.50"),
                            "quantity": evidence(2.0, "Tea 2 x 4.75 = 9.50"),
                            "unit_price": evidence(4.75, "Tea 2 x 4.75 = 9.50"),
                            "amount": evidence(9.5, "Tea 2 x 4.75 = 9.50")}],
            "subtotal": evidence(None), "tax": evidence(None),
            "total": evidence(total, quote)}


class Factory:
    """A provider per request, all answering from one script."""

    def __init__(self, replies):
        self.fake = FakeProvider(replies)

    def __call__(self):
        return self.fake


def client(tmp_path, replies, token=None):
    return TestClient(create_app(tmp_path / "data", Factory(replies), token=token, workers=1))


def wait(c, job, headers=None):
    for _ in range(200):
        r = c.get(f"/jobs/{job}", headers=headers).json()
        if r["status"] == "done":
            return r
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def test_extract_one_document(tmp_path):
    c = client(tmp_path, [answer()])
    r = c.post("/extract", files={"file": ("inv.txt", TEXT.encode())}, data={"repairs": "0"})
    assert r.status_code == 200
    body = r.json()
    assert body["data"]["total"] == 9.5 and body["document"] == "inv.txt"
    assert "recording" not in body and "input" not in body  # kept internal
    assert c.get("/health").json() == {"ok": True}
    assert "invoice" in c.get("/schemas").json()["builtin"]
    assert "fieldwise" in c.get("/").text


@pytest.mark.parametrize("files, data, status", [
    ({"file": ("a.exe", b"x")}, {}, 415),
    ({"file": ("a.txt", b"")}, {}, 400),
    ({"file": ("a.txt", b"x")}, {"route": "magic"}, 422),
    ({"file": ("a.txt", b"x")}, {"schema": "nope"}, 422),
])
def test_bad_requests(tmp_path, files, data, status):
    assert client(tmp_path, []).post("/extract", files=files, data=data).status_code == status


def test_token(tmp_path):
    c = client(tmp_path, [answer()], token="s3cret")
    assert c.get("/schemas").status_code == 401
    assert c.get("/schemas", headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert c.get("/schemas", headers={"Authorization": "Bearer s3cret"}).status_code == 200
    assert c.get("/health").status_code == 200  # for load balancers


def test_batch_job_and_exports(tmp_path):
    # the second document's total is not on its page: ungrounded, so it goes to review
    c = client(tmp_path, [answer(), answer(12.0, "Total 12.00"), answer(12.0, "Total 12.00")])
    files = [("files", ("a.txt", TEXT.encode())), ("files", ("b.txt", TEXT.encode())),
             ("files", ("a.txt", TEXT.encode()))]  # same name twice is kept apart
    r = c.post("/jobs", files=files, data={"repairs": "0"})
    assert r.status_code == 202
    job = r.json()["id"]
    done = wait(c, job)
    assert done["progress"] == "3/3"
    assert [d["name"] for d in done["documents"]] == ["a.txt", "b.txt", "a-1.txt"]
    assert [d["review"] for d in done["documents"]] == [0, 1, 1]
    assert all("recording" not in x for x in done["results"])

    rows = list(csv.reader(io.StringIO(c.get(f"/jobs/{job}/export.csv").content
                                       .decode("utf-8-sig"))))
    head = rows[0]
    assert head[:3] == ["document", "invoice_number", "invoice_date"]
    assert len(rows) == 4 and rows[1][head.index("total")] == "9.5"
    items = c.get(f"/jobs/{job}/line_items.csv").content.decode("utf-8-sig")
    assert "document,row,description,quantity,unit_price,amount" in items
    review = c.get(f"/jobs/{job}/review.csv").content.decode("utf-8-sig")
    assert "total" in review and "12.0" in review
    xlsx = c.get(f"/jobs/{job}/export.xlsx")
    assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"
    assert c.get(f"/jobs/{job}/nope.csv").status_code == 404
    assert c.get("/jobs/" + "0" * 32).status_code == 404
    assert c.get("/jobs/../../etc").status_code == 404

    # jobs are on disk: review and export work on them, and a restart still finds them
    results = tmp_path / "data" / "jobs" / job / "results"
    assert len(list(results.glob("*.json"))) == 3
    again = client(tmp_path, [])
    assert again.get(f"/jobs/{job}").json()["status"] == "done"


def test_a_failing_document_does_not_stop_the_job(tmp_path):
    c = client(tmp_path, ["not json", "still not json", answer()])
    files = [("files", ("bad.txt", TEXT.encode())), ("files", ("good.txt", TEXT.encode()))]
    done = wait(c, c.post("/jobs", files=files, data={"repairs": "0"}).json()["id"])
    assert [d["status"] for d in done["documents"]] == ["failed", "done"]
    assert "valid JSON" in done["documents"][0]["error"]
    rows = c.get(f"/jobs/{done['id']}/export.csv").content.decode("utf-8-sig")
    assert "valid JSON" in rows


def test_export_tables_and_files(tmp_path):
    results = [{"document": "a.pdf", "data": {"invoice_number": "A-1", "total": 5.0,
                                                "line_items": [{"description": "Tea",
                                                                "amount": 5.0}]},
                "fields": [{"path": "total", "value": 5.0, "confidence": 0.5,
                            "why": "in a business rule that failed", "quote": "5",
                            "page": 1}],
                "review": ["total"], "rules": {"violations": [{"rule": "sums"}]},
                "stats": {"cost_usd": 0.001}}]
    t = tables(results, INVOICE)
    assert set(t) == {"documents", "line_items", "review"}
    head, rows = t["documents"]
    assert rows[0][head.index("rules_failed")] == "sums"
    assert rows[0][head.index("lowest_confidence")] == 0.5
    written = export(results, INVOICE, tmp_path / "out.csv")
    assert [p.name for p in written] == ["out.csv", "out.line_items.csv", "out.review.csv"]
    (xlsx,) = export(results, INVOICE, tmp_path / "out.xlsx")
    from openpyxl import load_workbook

    wb = load_workbook(xlsx)
    assert wb.sheetnames == ["documents", "line_items", "review"]
    assert wb["line_items"]["C2"].value == "Tea"


def test_cli_export(tmp_path, monkeypatch, capsys):
    doc = tmp_path / "inv.txt"
    doc.write_text(TEXT, encoding="utf-8")
    fake = FakeProvider([answer()])
    monkeypatch.setattr(cli, "get_provider", lambda name, model=None: fake)
    assert cli.main(["extract", str(doc), "--out", str(tmp_path / "res"), "--repairs", "0"]) == 0
    saved = json.loads((tmp_path / "res" / "inv.json").read_text(encoding="utf-8"))
    assert saved["source"] == str(doc)
    assert cli.main(["export", str(tmp_path / "res"), "--out", str(tmp_path / "x.xlsx")]) == 0
    assert (tmp_path / "x.xlsx").is_file()
    assert cli.main(["export", str(tmp_path / "res"), "--out", str(tmp_path / "x.txt")]) == 2
    assert cli.main(["export", str(tmp_path / "nothing"), "--out", str(tmp_path / "y.csv")]) == 2
