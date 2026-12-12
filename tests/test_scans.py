"""Milestone 4: scans and photos, OCR, the image routes and approximate grounding."""

import json
from types import SimpleNamespace

import pytest

from fieldwise import cli
from fieldwise.document import Document, DocumentError, load_document
from fieldwise.extract import extract
from fieldwise.grounding import check_field, fuzzy_find_quote
from fieldwise.images import PageImage, lines_from_boxes
from fieldwise.providers.fake import FakeProvider, evidence
from fieldwise.schema import Field, load_schema
from fieldwise.synth import generate

INVOICE = load_schema("invoice")
IMG = PageImage(b"\xff\xd8fake", "image/jpeg")


def box(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def test_ocr_boxes_become_lines_in_reading_order():
    text = lines_from_boxes([
        (box(400, 52, 480, 70), "51.74"),
        (box(10, 50, 120, 70), "Subtotal:"),
        (box(10, 10, 200, 30), "INVOICE"),
        (box(130, 48, 160, 68), "GBP"),
    ])
    # same line despite a 2px tilt; a gap wider than two line heights keeps columns apart
    assert text == "INVOICE\nSubtotal: GBP  51.74"
    assert lines_from_boxes([]) == ""


OCR_PAGE = "KestrelOfficeSupply\nCustomer:RavenwoodAnalytlcs\nAmount due:f340.37\nlot3"


def field(value, quote, t="string"):
    return Field("x", t, None, value, 1, quote)


@pytest.mark.parametrize("value, quote, t, status", [
    ("Kestrel Office Supply", "Kestrel Office Supply", "string", "ok"),  # spaces don't count
    ("Ravenwood Analytics", "Customer: Ravenwood Analytics", "string", "fuzzy"),  # "Analytlcs"
    (340.37, "Amount due: £340.37", "number", "fuzzy"),
    (340.31, "Amount due: £340.31", "number", "quote_not_found"),  # digits must agree
    ("lot 9", "lot 9", "string", "quote_not_found"),  # too short for approximate matching
])
def test_quotes_match_ocr_text_approximately(value, quote, t, status):
    pytest.importorskip("rapidfuzz")
    doc = Document("scan.pdf", [OCR_PAGE], route="hybrid")
    assert check_field(field(value, quote, t), doc).status == status


def test_text_layer_documents_never_match_approximately():
    doc = Document("digital.pdf", [OCR_PAGE])
    f = check_field(field(340.37, "Amount due: £340.37", "number"), doc)
    assert f.status == "quote_not_found"


def test_fuzzy_match_prefers_the_best_page():
    pytest.importorskip("rapidfuzz")
    doc = Document("scan.pdf", ["Websitmockups,erpage 9", "Website mockups, per page, lot 9"],
                   route="ocr")
    assert fuzzy_find_quote("Website mockups per page lot 9", doc, 1)[0] == 2
    assert fuzzy_find_quote("Website mockups, per page, lot 3", doc, 1) is None


def _answer():
    return {"invoice_number": evidence("KE-1", "Invoice KE-1"),
            "total": evidence(9.5, "Total 9.50")}


@pytest.mark.parametrize("route, sees_text, sees_images", [
    ("ocr", True, False), ("vision", False, True), ("hybrid", True, True)])
def test_routes_decide_what_the_model_sees(route, sees_text, sees_images):
    doc = Document("scan.pdf", ["Invoice KE-1\nTotal 9.50"], [IMG] if sees_images else [], route)
    fake = FakeProvider([_answer()])
    x = extract(doc, INVOICE, fake, repairs=0)
    assert ("Total 9.50" in fake.prompts[0]) == sees_text
    assert fake.images[0] == ([IMG] if sees_images else [])
    assert x.to_json()["input"] == {"route": route, "pages": ["Invoice KE-1\nTotal 9.50"]}
    if route == "vision":
        assert "attached as 1 page image" in fake.prompts[0]


def test_repair_rounds_resend_the_images():
    doc = Document("scan.pdf", ["Invoice KE-1\nTotal 9.50"], [IMG], "vision")
    fake = FakeProvider([{"total": evidence(9.5, "Total 9.51")}, _answer()])
    extract(doc, INVOICE, fake, repairs=1)
    assert fake.images == [[IMG], [IMG]]


def test_providers_attach_images():
    from fieldwise.providers.claude import ClaudeProvider
    from fieldwise.providers.openai import OpenAIProvider

    sent = {}

    def claude_create(**kw):
        sent["claude"] = kw["messages"][0]["content"]
        return SimpleNamespace(model="m", content=[], usage=SimpleNamespace(
            input_tokens=1, output_tokens=1, cache_read_input_tokens=0,
            cache_creation_input_tokens=0))

    def openai_create(**kw):
        sent["openai"] = kw["messages"][1]["content"]
        return SimpleNamespace(model="m", choices=[], usage=None)

    ClaudeProvider(client=SimpleNamespace(messages=SimpleNamespace(create=claude_create))) \
        .complete("s", "p", {}, [IMG])
    OpenAIProvider(client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=openai_create)))).complete("s", "p", {}, [IMG])
    assert sent["claude"][0]["source"]["media_type"] == "image/jpeg"
    assert sent["claude"][-1] == {"type": "text", "text": "p"}
    assert sent["openai"][0]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_gemini_attaches_images():
    pytest.importorskip("google.genai")
    from fieldwise.providers.gemini import GeminiProvider

    sent = []

    def generate_content(**kw):
        sent.append(kw["contents"])
        return SimpleNamespace(text="{}", model_version="m", usage_metadata=None)

    GeminiProvider(client=SimpleNamespace(models=SimpleNamespace(
        generate_content=generate_content))).complete("s", "p", {}, [IMG])
    assert len(sent[0]) == 2 and sent[0][-1] == "p"


def test_route_errors(tmp_path):
    (tmp_path / "a.txt").write_text("Total 5", encoding="utf-8")
    with pytest.raises(DocumentError, match="unknown route"):
        load_document(tmp_path / "a.txt", "magic")
    with pytest.raises(DocumentError, match="needs a PDF or image"):
        load_document(tmp_path / "a.txt", "vision")
    assert load_document(tmp_path / "a.txt").route == "text"


# --- real images and OCR (slower: needs the scans extra) --------------------------------

@pytest.fixture(scope="module")
def scanned(tmp_path_factory):
    pytest.importorskip("pypdfium2")
    pytest.importorskip("rapidocr_onnxruntime")
    out = tmp_path_factory.mktemp("scans")
    return generate(out, 2, seed=2026, look="scan"), generate(out / "photos", 1, seed=2026,
                                                                look="photo")


def test_scans_have_no_text_layer_and_photos_are_jpegs(scanned):
    scans_, photos = scanned
    assert [p.suffix for p in scans_] == [".pdf", ".pdf"] and photos[0].suffix == ".jpg"
    with pytest.raises(DocumentError, match="no text layer"):
        load_document(scans_[0], "text")


def test_looks_are_reproducible(scanned, tmp_path):
    again = generate(tmp_path, 1, seed=2026, look="photo")
    assert again[0].read_bytes() == scanned[1][0].read_bytes()


def test_ocr_reads_a_scan_and_auto_picks_vision(scanned):
    pdf = scanned[0][0]
    truth = json.loads(pdf.with_suffix(".json").read_text(encoding="utf-8"))
    doc = load_document(pdf)
    assert doc.route == "vision" and len(doc.images) == 1
    assert doc.images[0].mime == "image/jpeg" and doc.images[0].data[:2] == b"\xff\xd8"
    text = doc.pages[0].replace(" ", "")
    assert truth["invoice_number"].replace(" ", "") in text
    assert f"{truth['total']:,.2f}".replace(",", "") in text.replace(",", "")


def test_eval_replays_recorded_ocr_without_running_ocr(scanned, tmp_path, monkeypatch):
    pdf = scanned[0][0]
    truth = json.loads(pdf.with_suffix(".json").read_text(encoding="utf-8"))
    fake = FakeProvider([{"invoice_number": evidence(truth["invoice_number"])}] * 4)
    monkeypatch.setattr(cli, "get_provider", lambda name, model=None: fake)
    run = tmp_path / "run"
    args = ["eval", str(pdf), "--route", "ocr", "--out", str(run)]
    assert cli.main(args) == 0
    saved = next((run / "results").rglob("*.json"))
    assert json.loads(saved.read_text(encoding="utf-8"))["input"]["route"] == "ocr"

    import fieldwise.document as document

    def no_ocr(img):
        raise AssertionError("replay must use the recorded OCR text")

    monkeypatch.setattr(document, "ocr", no_ocr)
    assert cli.main(["eval", str(pdf), "--replay", str(run),
                     "--baseline", str(run / "scores.json")]) == 0


@pytest.mark.parametrize("quote, iso, ok", [
    ("Date of issue 5May2026", "2026-05-05", True),
    ("Billing date:June 18,2026", "2026-06-18", True),
    ("Billing date:June 18,2026", "2026-06-19", False),
    ("Payment due 4June2026", "2026-06-04", True),
])
def test_dates_are_read_from_squashed_ocr_text(quote, iso, ok):
    from fieldwise.grounding import value_in_quote

    assert value_in_quote(Field("d", "string", "date", iso, 1, quote), quote) is ok


def test_repair_cannot_win_by_deleting_values():
    """Found by the scan evals: emptying an unverified field removed its issue, so an
    answer with fewer values beat a correct one."""
    doc = Document("scan.pdf", ["Invoice KE-1\nIssued 5-May-26\nTotal 9.50"], route="ocr")
    first = {**_answer(), "invoice_date": evidence("2026-05-05", "Issued on 5 May 2026")}
    emptied = {**_answer(), "invoice_date": evidence(None)}
    x = extract(doc, INVOICE, FakeProvider([first, emptied]), repairs=1)
    assert x.repairs == 1 and not x.repaired
    assert x.data["invoice_date"] == "2026-05-05"
    fake = FakeProvider([first, emptied])
    extract(doc, INVOICE, fake, repairs=1)
    assert "never drop a value" in fake.prompts[1].replace("\n", " ")


def test_repair_on_images_says_the_ocr_can_be_wrong():
    doc = Document("scan.pdf", ["Invoice KE-1\nTotal 9.50"], [IMG], "hybrid")
    fake = FakeProvider([{"total": evidence(9.5, "Total 9.51")}, _answer()])
    extract(doc, INVOICE, fake, repairs=1)
    assert "never copy an OCR mistake" in fake.prompts[1]
    fake = FakeProvider([{"total": evidence(9.5, "Total 9.51")}, _answer()])
    extract(Document("a.pdf", ["Invoice KE-1\nTotal 9.50"]), INVOICE, fake, repairs=1)
    assert "OCR" not in fake.prompts[1]
