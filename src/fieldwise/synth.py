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
LAYOUTS = ("classic", "modern", "statement")


@dataclass
class Invoice:
    truth: dict
    layout: str
    vendor_lines: list[str]
    prefix: str
    tax_rate: float


def _money(v: float, layout: str) -> str:
    s = f"{v:,.2f}"
    if layout == "modern":  # European style: 1.234,50
        s = s.replace(",", "_").replace(".", ",").replace("_", ".")
    return s


def _date(d: date, layout: str) -> str:
    return {"classic": d.strftime("%d/%m/%Y") if d.day > 12 else d.strftime("%d %b %Y"),
            "modern": d.isoformat(),
            "statement": d.strftime("%B %d, %Y").replace(" 0", " ")}[layout]


def make_invoice(seed: int) -> Invoice:
    r = random.Random(seed)
    vendor, address, kind = r.choice(VENDORS)
    code, prefix = CURRENCY[address[-1]]
    layout = LAYOUTS[seed % len(LAYOUTS)]
    issued = date(2026, 1, 1) + timedelta(days=r.randrange(0, 330))
    due = issued + timedelta(days=r.choice([14, 30, 45])) if r.random() < 0.75 else None
    tax_rate = TAX_RATE[code] if r.random() < 0.8 else 0.0
    items = []
    for desc, lo, hi in r.sample(ITEMS[kind], r.randint(1, 4)):
        hourly = "hour" in desc and r.random() < 0.5
        qty = r.choice([1.5, 2.5, 7.5, 12.5]) if hourly else float(r.randint(1, 12))
        price = round(r.uniform(lo, hi), 2) if code != "PKR" else float(r.randrange(lo, hi, 50))
        items.append({"description": desc, "quantity": qty, "unit_price": price,
                      "amount": round(qty * price, 2)})
    subtotal = round(sum(i["amount"] for i in items), 2)
    tax = round(subtotal * tax_rate, 2)
    number = {"classic": f"INV-{issued.year}-{r.randint(100, 9999):04d}",
              "modern": f"{r.randint(10, 99)}/{issued.strftime('%y')}-{r.randint(1000, 9999)}",
              "statement": f"{vendor[:2].upper()}{r.randint(100000, 999999)}"}[layout]
    truth = {"invoice_number": number, "invoice_date": issued.isoformat(),
             "due_date": due.isoformat() if due else None, "vendor_name": vendor,
             "vendor_address": ", ".join(address), "customer_name": r.choice(CUSTOMERS),
             "currency": code, "line_items": items, "subtotal": subtotal,
             "tax": tax if tax_rate else None, "total": round(subtotal + tax, 2)}
    return Invoice(truth, layout, address, prefix, tax_rate)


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
        return inv.prefix + _money(v, lay)

    if lay == "classic":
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
        heads = ("Description", "Qty", "Unit price", "Amount") if lay == "classic" else \
            ("Item", "Qty", "Rate", "Line total")
        pdf.set_font("Helvetica", "B", 10)
        for w, h in zip(widths, heads, strict=True):
            pdf.cell(w, 7, h, border="B", align="L" if h in ("Description", "Item") else "R")
        pdf.ln()
        pdf.set_font("Helvetica", "", 10)
        for it in t["line_items"]:
            qty = f"{it['quantity']:g}"
            cells = (it["description"], qty.replace(".", ",") if lay == "modern" else qty,
                     m(it["unit_price"]),
                     m(it["amount"]))
            for i, (w, c) in enumerate(zip(widths, cells, strict=True)):
                pdf.cell(w, 6.5, c, align="L" if i == 0 else "R")
            pdf.ln()
    pdf.ln(4)

    labels = {"classic": ("Subtotal", "VAT" if t["currency"] == "GBP" else "Tax", "Total Due"),
              "modern": ("Net", "VAT", "Gross total"),
              "statement": ("Sum of charges", "Sales tax", "Amount due")}[lay]
    rate = f" ({inv.tax_rate * 100:g}%)"
    rows = [(labels[0], t["subtotal"])]
    if t["tax"] is not None:
        rows.append((labels[1] + rate, t["tax"]))
    rows.append((labels[2], t["total"]))
    for label, v in rows:
        line(f"{label}: {m(v)}", style="B" if label == labels[2] else "", align="R")
    pdf.ln(8)
    line("Thank you for your business.", 9, "I")
    pdf.output(str(path))


def generate(out: Path, count: int, seed: int = 1) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for i in range(count):
        inv = make_invoice(seed * 1000 + i)
        pdf = out / f"invoice-{i + 1:03d}.pdf"
        render_pdf(inv, pdf)
        pdf.with_suffix(".json").write_text(json.dumps(inv.truth, indent=2) + "\n",
                                            encoding="utf-8")
        paths.append(pdf)
    return paths
