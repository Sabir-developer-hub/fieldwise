"""Synthetic invoices with a perfect answer key.

Each invoice is random but reproducible (seeded), rendered to PDF in one of three layouts
that differ the way real invoices do: label wording, date formats, number formats
(1,234.50 vs 1.234,50), table vs one-line items, and optional fields (no due date, no tax).
The truth JSON matches the built-in "invoice" schema exactly, so extraction can be scored
field by field without hand labelling. All companies and people are invented.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

VENDORS = [
    ("Kestrel Office Supply", ["41 Larkspur Road", "Leeds LS2 7HD", "United Kingdom"], "office"),
    ("Bluegate Logistics Ltd", ["Unit 9, Harbour Park", "Felixstowe IP11 3QR", "United Kingdom"],
     "logistics"),
    ("Quartzline Software Inc.", ["2200 Cedar Avenue, Suite 400", "Austin, TX 78701", "USA"],
     "software"),
    ("Meridian Lab Equipment", ["Industriestrasse 18", "70565 Stuttgart", "Germany"], "lab"),
    ("Copperleaf Catering Co.", ["88 Wharf Street", "Portland, OR 97209", "USA"], "catering"),
    ("Saffron Print House", ["Plot 14, I-9/2", "Islamabad 44000", "Pakistan"], "print"),
    ("Northgate Design Studio", ["Keizersgracht 210", "1016 DZ Amsterdam", "Netherlands"],
     "design"),
]
CUSTOMERS = ["Hollis & Grant LLP", "Ravenwood Analytics", "Tamarind Health Clinic",
             "Fernhill Primary School", "Orchid Bay Hotel", "Ironbridge Robotics",
             "Lakeshore Dental Group", "Pinecrest Property Management", "Aurora Mobile Ltd"]
ITEMS = {
    "office": [("A4 copy paper, 5-ream box", 18, 42), ("Ergonomic office chair", 120, 340),
               ("Whiteboard markers, pack of 12", 6, 15), ("Desk lamp, LED", 22, 60),
               ("Toner cartridge, black", 45, 110)],
    "logistics": [("Pallet storage, per week", 8, 20), ("Container drayage", 300, 900),
                  ("Customs clearance fee", 90, 250), ("Fuel surcharge", 25, 120),
                  ("Last-mile delivery", 12, 40)],
    "software": [("API platform subscription, monthly", 199, 1200), ("Support hours", 85, 160),
                 ("Additional user seats", 12, 35), ("Data migration service", 900, 4000),
                 ("Onboarding workshop", 600, 1800)],
    "lab": [("Pipette set, adjustable", 90, 260), ("Centrifuge tubes, case of 500", 35, 80),
            ("Calibration service", 150, 450), ("Nitrile gloves, box of 100", 7, 16),
            ("Benchtop pH meter", 280, 760)],
    "catering": [("Lunch buffet, per guest", 14, 32), ("Coffee service, per hour", 40, 95),
                 ("Dessert platter", 55, 140), ("Staffing, per hour", 22, 45),
                 ("Equipment rental", 80, 300)],
    "print": [("Business cards, 500 pcs", 2500, 6000), ("A1 poster print", 1200, 3500),
              ("Brochure, tri-fold, 1000 pcs", 18000, 42000), ("Banner, vinyl", 5000, 15000),
              ("Design proof revision", 1500, 4000)],
    "design": [("Logo design", 600, 2400), ("Brand guidelines document", 900, 3000),
               ("Website mockups, per page", 250, 700), ("Design hours", 60, 120),
               ("Stock image licence", 20, 90)],
}
# currency by country of the vendor, as printed: (code, symbol-or-code prefix)
CURRENCY = {"United Kingdom": ("GBP", "£"), "USA": ("USD", "$"), "Germany": ("EUR", "EUR "),
            "Pakistan": ("PKR", "Rs. "), "Netherlands": ("EUR", "EUR ")}
TAX_RATE = {"GBP": 0.20, "USD": 0.0825, "EUR": 0.19, "PKR": 0.17}
LAYOUTS = ("classic", "modern", "statement", "detailed")


@dataclass
class Invoice:
    truth: dict
    layout: str
    vendor_lines: list[str]
    prefix: str
    tax_rate: float
    discount_rate: float = 0.0


def _money(v: float, layout: str) -> str:
    s = f"{v:,.2f}"
    if layout == "modern":  # European style: 1.234,50
        s = s.replace(",", "_").replace(".", ",").replace("_", ".")
    return s


def _date(d: date, layout: str) -> str:
    return {"classic": d.strftime("%d/%m/%Y") if d.day > 12 else d.strftime("%d %b %Y"),
            "modern": d.isoformat(),
            "statement": d.strftime("%B %d, %Y").replace(" 0", " "),
            "detailed": d.strftime("%d %B %Y").lstrip("0")}[layout]


ERRORS = ("line_math", "subtotal_sum", "total_typo")
# the invoice-schema rule each kind of printed mistake should make fail
EXPECTED_RULE = {"line_math": "quantity x unit price = amount",
                 "subtotal_sum": "line items add up to the subtotal",
                 "total_typo": "subtotal - discount + tax = total"}


def _typo(v: float, r: random.Random) -> float:
    """Swap two adjacent different digits, like a keying mistake: 1,234.56 -> 1,324.56."""
    digits = list(f"{v:.2f}".replace(".", ""))
    spots = [i for i in range(len(digits) - 1) if digits[i] != digits[i + 1]]
    i = r.choice(spots)
    digits[i], digits[i + 1] = digits[i + 1], digits[i]
    return int("".join(digits)) / 100


def make_invoice(seed: int, error: str | None = None) -> Invoice:
    """A consistent invoice, or with `error` one the vendor got wrong (see ERRORS).

    The answer key always holds what is printed: extraction should report the document,
    and the rules should flag that it does not add up.
    """
    r = random.Random(seed)
    vendor, address, kind = r.choice(VENDORS)
    code, prefix = CURRENCY[address[-1]]
    layout = LAYOUTS[seed % len(LAYOUTS)]
    issued = date(2026, 1, 1) + timedelta(days=r.randrange(0, 330))
    due = issued + timedelta(days=r.choice([14, 30, 45])) if r.random() < 0.75 else None
    tax_rate = TAX_RATE[code] if r.random() < 0.8 else 0.0
    items = []
    if layout == "detailed":  # long invoices: repeat catalogue items as separate lots
        picks = [r.choice(ITEMS[kind]) for _ in range(r.randint(8, 14))]
        picks = [(f"{d}, lot {i + 1}", lo, hi) for i, (d, lo, hi) in enumerate(picks)]
    else:
        picks = r.sample(ITEMS[kind], r.randint(1, 4))
    for desc, lo, hi in picks:
        hourly = "hour" in desc and r.random() < 0.5
        qty = r.choice([1.5, 2.5, 7.5, 12.5]) if hourly else float(r.randint(1, 12))
        price = round(r.uniform(lo, hi), 2) if code != "PKR" else float(r.randrange(lo, hi, 50))
        items.append({"description": desc, "quantity": qty, "unit_price": price,
                      "amount": round(qty * price, 2)})
    if error == "line_math":  # one line's amount does not match quantity x price
        bad = r.randrange(len(items))
        items[bad]["amount"] = round(items[bad]["amount"] + r.choice([1.0, 10.0, 0.9]), 2)
    subtotal = round(sum(i["amount"] for i in items), 2)
    if error == "subtotal_sum":  # the subtotal is not the sum of the lines
        subtotal = round(subtotal + r.choice([10.0, 100.0]), 2)
    discount_rate = r.choice([0.05, 0.1, 0.15]) if layout == "detailed" else 0.0
    discount = round(subtotal * discount_rate, 2)
    tax = round((subtotal - discount) * tax_rate, 2)
    number = {"classic": f"INV-{issued.year}-{r.randint(100, 9999):04d}",
              "modern": f"{r.randint(10, 99)}/{issued.strftime('%y')}-{r.randint(1000, 9999)}",
              "statement": f"{vendor[:2].upper()}{r.randint(100000, 999999)}",
              "detailed": f"TI/{issued.year}/{r.randint(1, 999):03d}"}[layout]
    truth = {"invoice_number": number, "invoice_date": issued.isoformat(),
             "due_date": due.isoformat() if due else None, "vendor_name": vendor,
             "vendor_address": ", ".join(address), "customer_name": r.choice(CUSTOMERS),
             "currency": code, "line_items": items, "subtotal": subtotal,
             "discount": discount if discount_rate else None,
             "tax": tax if tax_rate else None, "total": round(subtotal - discount + tax, 2)}
    if error == "total_typo":
        truth["total"] = _typo(truth["total"], r)
    return Invoice(truth, layout, address, prefix, tax_rate, discount_rate)


def render_pdf(inv: Invoice, path: Path) -> None:
    from fpdf import FPDF

    t, lay = inv.truth, inv.layout
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", size=10)

    def line(text: str, size: int = 10, style: str = "", align: str = "L", h: float = 5.5):
        pdf.set_font("Helvetica", style, size)
        pdf.cell(0, h, text, align=align, new_x="LMARGIN", new_y="NEXT")

    def m(v: float) -> str:
        return ("-" if v < 0 else "") + inv.prefix + _money(abs(v), lay)

    if lay == "detailed":
        line("TAX INVOICE", 18, "B", h=9)
        line(t["vendor_name"], 11, "B")
        line(", ".join(inv.vendor_lines), 9)
        pdf.ln(3)
        line(f"Invoice number   {t['invoice_number']}")
        line(f"Date of issue    {_date(date.fromisoformat(t['invoice_date']), lay)}")
        if t["due_date"]:
            line(f"Payment due      {_date(date.fromisoformat(t['due_date']), lay)}")
        line(f"Billed to        {t['customer_name']}")
        line(f"Currency         {t['currency']}")
    elif lay == "classic":
        line("INVOICE", 20, "B", h=10)
        line(t["vendor_name"], 12, "B")
        for a in inv.vendor_lines:
            line(a)
        pdf.ln(4)
        line(f"Invoice No: {t['invoice_number']}")
        line(f"Invoice Date: {_date(date.fromisoformat(t['invoice_date']), lay)}")
        if t["due_date"]:
            line(f"Due Date: {_date(date.fromisoformat(t['due_date']), lay)}")
        line(f"Currency: {t['currency']}")
        pdf.ln(3)
        line("Bill To:", style="B")
        line(t["customer_name"])
    elif lay == "modern":
        line(t["vendor_name"].upper(), 16, "B", h=8)
        line(" | ".join(inv.vendor_lines), 9)
        pdf.ln(5)
        line(f"Rechnung / Invoice  {t['invoice_number']}", 13, "B")
        meta = f"Issued {_date(date.fromisoformat(t['invoice_date']), lay)}"
        if t["due_date"]:
            meta += f"   Payable by {_date(date.fromisoformat(t['due_date']), lay)}"
        line(meta)
        line(f"Client: {t['customer_name']}")
        line(f"All amounts in {t['currency']}")
    else:
        line(t["vendor_name"], 14, "B", align="R")
        for a in inv.vendor_lines:
            line(a, 9, align="R")
        pdf.ln(6)
        line("STATEMENT OF CHARGES", 13, "B")
        line(f"Reference: {t['invoice_number']}")
        line(f"Billing date: {_date(date.fromisoformat(t['invoice_date']), lay)}")
        if t["due_date"]:
            line(f"Please pay by {_date(date.fromisoformat(t['due_date']), lay)}")
        line(f"Customer: {t['customer_name']}")
        line(f"Amounts in {t['currency']}")
    pdf.ln(5)

    if lay == "statement":  # one line per item, no table
        for it in t["line_items"]:
            q = f"{it['quantity']:g}"
            line(f"{q} x {it['description']} @ {m(it['unit_price'])} = {m(it['amount'])}")
    else:
        widths = (90, 20, 35, 35)
        heads = ("Description", "Qty", "Unit price", "Amount") if lay in ("classic", "detailed") \
            else ("Item", "Qty", "Rate", "Line total")

        def header() -> None:
            pdf.set_font("Helvetica", "B", 10)
            for w, h in zip(widths, heads, strict=True):
                pdf.cell(w, 7, h, border="B", align="L" if h in ("Description", "Item") else "R")
            pdf.ln()
            pdf.set_font("Helvetica", "", 10)

        header()
        split = len(t["line_items"]) // 2 if lay == "detailed" else None
        for n, it in enumerate(t["line_items"]):
            if n == split:  # the table continues on page 2, header repeated
                line("Continued on page 2", 8, "I")
                pdf.add_page()
                line(f"Invoice {t['invoice_number']} (continued), page 2 of 2", 9, "I")
                pdf.ln(2)
                header()
            qty = f"{it['quantity']:g}"
            cells = (it["description"], qty.replace(".", ",") if lay == "modern" else qty,
                     m(it["unit_price"]),
                     m(it["amount"]))
            for i, (w, c) in enumerate(zip(widths, cells, strict=True)):
                pdf.cell(w, 6.5, c, align="L" if i == 0 else "R")
            pdf.ln()
    pdf.ln(4)

    labels = {"classic": ("Subtotal", "VAT" if t["currency"] == "GBP" else "Tax", "Total Due"),
              "detailed": ("Subtotal", "Tax", "Total payable"),
              "modern": ("Net", "VAT", "Gross total"),
              "statement": ("Sum of charges", "Sales tax", "Amount due")}[lay]
    rate = f" ({inv.tax_rate * 100:g}%)"
    rows = [(labels[0], t["subtotal"])]
    if t["discount"] is not None:
        rows.append((f"Discount ({inv.discount_rate * 100:g}%)", -t["discount"]))
    if t["tax"] is not None:
        rows.append((labels[1] + rate, t["tax"]))
    rows.append((labels[2], t["total"]))
    for label, v in rows:
        line(f"{label}: {m(v)}", style="B" if label == labels[2] else "", align="R")
    pdf.ln(8)
    line("Thank you for your business.", 9, "I")
    pdf.output(str(path))


def generate(out: Path, count: int, seed: int = 1, errors: float = 0.0,
             look: str = "pdf") -> list[Path]:
    """Write invoices and answer keys; a fraction `errors` of them contain a printed mistake.

    `look` "scan" or "photo" turns each invoice into a scanned PDF or a phone photo (see
    looks.py). The same seed gives the same invoices in every look, with the same keys.

    The kind of mistake is recorded in the answer key as "_printed_error", and the rule it
    should make fail as "_expected_violations" (keys starting with "_" are not part of the
    schema; `fieldwise eval` reads the second one).
    """
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for i in range(count):
        r = random.Random(seed * 7919 + i)
        error = r.choice(ERRORS) if r.random() < errors else None
        inv = make_invoice(seed * 1000 + i, error)
        pdf = out / f"invoice-{i + 1:03d}.pdf"
        render_pdf(inv, pdf)
        if look != "pdf":
            from fieldwise.looks import write

            pdf = write(pdf, look, seed * 1000 + i)
        key = dict(inv.truth)
        if error:
            key.update(_printed_error=error, _expected_violations=[EXPECTED_RULE[error]])
        pdf.with_suffix(".json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
        paths.append(pdf)
    return paths
