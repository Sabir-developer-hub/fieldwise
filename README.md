# fieldwise

**Pull structured data out of documents, with evidence for every field.**

[![CI](https://github.com/Sabir-developer-hub/fieldwise/actions/workflows/ci.yml/badge.svg)](https://github.com/Sabir-developer-hub/fieldwise/actions/workflows/ci.yml)

> Status: early development (milestone 1 of 7). See the roadmap below.

Give fieldwise a PDF and a schema (or use the built-in invoice schema), and it returns clean JSON. Every value comes with the **page and exact text it was read from**, and fieldwise checks that text against the document before you see the result. Values it cannot verify are flagged for review instead of silently passing as correct.

```text
$ fieldwise extract examples/invoices/invoice-002.pdf
invoice-002.pdf
  [ok] invoice_number             "KE827376"
  [ok] invoice_date               "2026-10-09"
  [ok] vendor_name                "Kestrel Office Supply"
  [ok] vendor_address             "41 Larkspur Road, Leeds LS2 7HD, United Kingdom"
  [ok] line_items[0].description  "Ergonomic office chair"
  [ok] line_items[0].quantity     7.0
  [ok] line_items[0].unit_price   221.29
  ...
  [ok] total                      2277.4
  22 fields filled, 22 grounded in the document, 0 to review | gemini-3.1-flash-lite, 1 call(s), 1,658 tokens, $0.00198, 3.3s
```

The JSON goes to stdout and the check summary goes to stderr, so `fieldwise extract a.pdf > a.json` gives you just the data.

## Why

Extraction is easy to demo and hard to trust. A model that reads an invoice will happily return a total from the subtotal line, a due date the document never printed, or a quantity from the neighbouring column, all in perfectly valid JSON. Checking that the JSON matches the schema doesn't catch any of these.

fieldwise asks the model for a quote next to every value and then checks two things:

1. **The quote is really in the document.** An invented or paraphrased quote fails.
2. **The value is really in the quote.** `1.234,50`, `1,234.50` and `1234.5` are the same number; `14 Mar 2026`, `14/03/2026` and `2026-03-14` are the same date.

| status | meaning |
|---|---|
| `ok` | the quote is in the document and contains the value |
| `empty` | no value: the document doesn't show this field |
| `no_quote` | a value without evidence: can't be verified |
| `quote_not_found` | the quote is not in the document (invented or paraphrased) |
| `value_not_in_quote` | the quote is real but doesn't contain the value |

This runs on every document at no extra model cost and needs no labelled data. It cannot catch a value that is really printed but belongs to a different field (the subtotal reported as the total). That needs field-level evals, which come in milestone 3.

## Before you start: you need an API key

fieldwise runs on a hosted language model, so it needs **your own API key**. Keys go in a file named **`.env` in the project's root folder** (next to `pyproject.toml`):

1. Copy the template: `copy .env.example .env` (Windows) or `cp .env.example .env` (macOS/Linux).
2. Fill in the key for your provider: `GEMINI_API_KEY=...`, `OPENAI_API_KEY=...` or `ANTHROPIC_API_KEY=...`.
3. Set `FIELDWISE_PROVIDER` in the same file to `gemini`, `openai` or `claude`.

`.env` is in `.gitignore`: never commit it or share your key. Get a key from [Google AI Studio](https://aistudio.google.com/apikey), the [OpenAI platform](https://platform.openai.com/api-keys) or the [Anthropic Console](https://console.anthropic.com/).

**A paid key is recommended.** Every result in this README was produced on Gemini's free tier, but:

- **Speed and accuracy depend on the provider and model behind your key.** The numbers here are for Gemini 3.1 Flash-Lite and will differ on other models.
- **Free tiers are rate-limited** and may use your documents for training. Don't send real invoices, contracts or personal documents through a free tier. A paid key removes the limits, and one invoice costs a fraction of a cent.

## Quick start

```bash
git clone https://github.com/Sabir-developer-hub/fieldwise.git
cd fieldwise
python -m venv .venv
.venv\Scripts\activate              # Windows; on macOS/Linux: source .venv/bin/activate
pip install -e ".[gemini,synth]"    # or .[openai] / .[claude]
copy .env.example .env              # then add your key (see above)

fieldwise extract examples/invoices/invoice-001.pdf
fieldwise extract examples/invoices/*.pdf --out results/   # one full JSON per document
fieldwise generate --out my-invoices --count 20            # more synthetic test invoices
```

## Results so far

Six synthetic invoices (`examples/invoices`, three different layouts), extracted live with Gemini 3.1 Flash-Lite on the free tier and compared with their answer keys:

| | result |
|---|---|
| fields matching the answer key exactly | **118 / 120** |
| filled fields grounded in the document | **117 / 117** |
| fields flagged for review | 0 |
| cost per invoice (paid-tier price) | ~$0.0016 |
| time per invoice | 2–6 s |

Both mismatches are the same case: one layout prints the vendor name in capitals (`MERIDIAN LAB EQUIPMENT`), and the model copied it exactly as printed. Whether that counts as an error is a scoring decision, made in milestone 3. These are clean, digital, synthetic PDFs: a starting point, not a claim about real-world documents. Scans, photos and public receipt datasets come in milestone 4.

## Synthetic invoices with an answer key

`fieldwise generate` writes realistic invoices as PDFs, each with a JSON answer key that matches the `invoice` schema exactly. The invoices are random but reproducible (`--seed`), and all companies are invented. They vary the way real invoices do:

- **Three layouts:** a classic table, a European style (`1.234,50`, ISO dates, uppercase vendor) and a statement with one line per item.
- **Different labels** for the same field: "Invoice No", "Reference", "Rechnung / Invoice".
- **Different date formats:** `14/03/2026`, `14 Mar 2026`, `March 14, 2026`, `2026-03-14`.
- **Four currencies**, fractional quantities, and optional fields that are sometimes missing (no due date, no tax).

Because every value is known, accuracy can be measured field by field with no hand labelling. A test generates 12 invoices and checks that every answer-key value can be found in its PDF's text, so the generator and the checker can't drift apart.

## Schemas

The built-in `invoice` schema covers number, dates, vendor, customer, currency, line items, subtotal, tax and total (`fieldwise schema invoice`). Your own schema is a small, strict subset of JSON Schema:

```json
{"type": "object", "required": ["total"], "properties": {
  "po_number":  {"type": "string", "description": "purchase order reference"},
  "order_date": {"type": "string", "format": "date"},
  "total":      {"type": "number"},
  "items": {"type": "array", "items": {"type": "object", "properties": {
      "sku": {"type": "string"}, "qty": {"type": "integer"}}}}}}
```

```bash
fieldwise extract order.pdf --schema my-schema.json
```

Supported features: `object`, `array`, `string` (with optional `"format": "date"`), `number`, `integer`, `boolean`, plus `description` and `required`. Anything else is rejected up front, so a schema never silently means something different from what the model was asked for.

Behind the scenes every value in the schema is wrapped as `{value, page, quote}` before it goes to the model. Each provider uses its native structured-output mechanism: a Gemini response schema, an OpenAI `json_schema` response format, or a Claude forced tool call. Near-misses are normalised (`"1,234.50"` becomes `1234.5`; an unambiguous `"March 4, 2026"` becomes `2026-03-04`), and type problems and missing required fields are reported. A reply that isn't valid JSON is retried once.

## Commands

| command | what it does |
|---|---|
| `fieldwise extract <files> [--schema invoice\|file.json] [--provider gemini\|openai\|claude] [--model M] [--full] [--out DIR]` | Extract and check; `--full` prints evidence and stats too. |
| `fieldwise generate --out DIR [--count N] [--seed S]` | Synthetic invoices with answer keys. |
| `fieldwise schema [name]` | List built-in schemas or print one. |

## Roadmap

- [x] **M1 Core extraction**: schema subset, evidence for every field, grounding checks, Gemini/OpenAI/Claude structured output, synthetic invoice generator, CLI, tests, CI
- [ ] **M2 Validation and repair**: business rules (line items add up to the subtotal, tax + subtotal = total, dates in order) and a targeted retry when one fails
- [ ] **M3 Field-level evals**: exact and normalised match per field, whole-document accuracy, cost per page, CI regression gate
- [ ] **M4 Scans and photos**: OCR route vs vision-model route, on public receipt and form datasets
- [ ] **M5 Confidence and review**: check that confidence means something, plus a review page where corrections become new test data
- [ ] **M6 Service**: batch API, CSV/Excel export, Docker, demo
- [ ] **M7 Benchmarks**: models × routes × prompts on accuracy, cost and speed

## Development

```bash
pip install -e ".[dev]"
ruff check src tests
pytest -q          # 34 offline tests, no API key needed
```

## License

MIT
