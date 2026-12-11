# fieldwise

**Pull structured data out of documents, with evidence for every field.**

[![CI](https://github.com/Sabir-developer-hub/fieldwise/actions/workflows/ci.yml/badge.svg)](https://github.com/Sabir-developer-hub/fieldwise/actions/workflows/ci.yml)

> Status: early development (milestone 3 of 7). See the roadmap below.

Give fieldwise a PDF and a schema (or use the built-in invoice schema), and it returns clean JSON. Every value comes with the **page and exact text it was read from**, and fieldwise checks that text against the document before you see the result. It also checks that the numbers agree with each other (line items add up to the subtotal, and so on). Values it cannot verify are flagged for review instead of silently passing as correct.

```text
$ fieldwise extract examples/invoices/invoice-003.pdf
invoice-003.pdf
  [ok] invoice_number             "KE545358"
  [ok] invoice_date               "2026-06-18"
  [ok] due_date                   "2026-08-02"
  [ok] vendor_name                "Kestrel Office Supply"
  [ok] vendor_address             "41 Larkspur Road, Leeds LS2 7HD, United Kingdom"
  [ok] customer_name              "Ravenwood Analytics"
  [ok] currency                   "GBP"
  [ok] line_items[0].description  "A4 copy paper, 5-ream box"
  [ok] line_items[0].quantity     2.0
  [ok] line_items[0].unit_price   25.87
  [ok] line_items[0].amount       51.74
  [ok] line_items[1].description  "Toner cartridge, black"
  [ok] line_items[1].quantity     3.0
  [ok] line_items[1].unit_price   77.3
  [ok] line_items[1].amount       231.9
  [ok] subtotal                   283.64
  [--] discount
  [ok] tax                        56.73
  [ok] total                      340.37
  rules: 5/5 passed
  18 fields filled, 18 grounded in the document, 0 to review | gemini-3.1-flash-lite, 1 call(s), 1,392 tokens, $0.00162, 3.4s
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

This runs on every document at no extra model cost and needs no labelled data. On its own it cannot catch a value that is really printed but belongs to a different field (the subtotal reported as the total). The business rules below catch many of those, and the field-level evals below measure the rest.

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

## Business rules and repair

Grounding checks each value against the page. Rules check the values against each other. The built-in invoice schema has four:

| rule | catches |
|---|---|
| line items add up to the subtotal | a missed or duplicated row, a misread amount |
| subtotal - discount + tax = total | the subtotal or tax read from the wrong line |
| quantity x unit price = amount, per row | a number taken from the neighbouring column |
| due date is not before the invoice date | swapped or misread dates |

When a rule fails, or a value is ungrounded, fieldwise runs **one targeted repair round**. It tells the model exactly which fields disagree and by how much, shows it its previous answer, and asks it to re-read those fields. Two safeguards keep the repair honest:

- The model is told to keep numbers exactly as printed and **never change a value just to make the arithmetic work**. If it does anyway, the invented number fails grounding, because it isn't on the page.
- A repaired answer replaces the first one **only if it has fewer issues**, so a repair round can never make the result worse.

When a rule still fails and every value in it was verified against the page, fieldwise says so: the document itself doesn't add up. That's a vendor error for a person to look at, not a misread.

```text
  rule failed: line_items[1]: 9.00 x 13.76 = 123.84, but amount is 133.84
               (every value is printed this way: the document itself may not add up)
  rules: 4/5 passed
  repair: 1 issue(s) found, 1 round(s), not better, first answer kept
```

Rules live in the schema, so your own schemas can have them too:

```json
"rules": [
  {"name": "items add up", "sum": ["items[].amount"], "equals": "total"},
  {"sum": ["subtotal", "tax"], "minus": ["discount"], "equals": "total", "tolerance": 0.05},
  {"row": "items", "product": ["qty", "price"], "equals": "amount"},
  {"date_order": ["order_date", "ship_date"]}
]
```

`[]` means every item of a list. A missing optional value never causes a false alarm: a null term in a sum counts as 0, and rows or dates with missing values are skipped. Rules that point at fields that don't exist, or at the wrong type, are rejected when the schema loads.

## Evals

`fieldwise eval` runs extraction over a folder of documents with answer keys and scores every field:

```bash
fieldwise eval examples/invoices examples/invoices-with-errors --out evals/runs/my-run
```

Each field gets one outcome. `exact`, `match` and `empty` count as correct.

| outcome | meaning |
|---|---|
| `exact` | exactly the value in the answer key |
| `match` | right apart from letter case, spacing or punctuation (`ACME LTD.` vs `Acme Ltd`) |
| `empty` | correctly left empty: the document doesn't have this field |
| `wrong` | a different value |
| `missed` | left empty, but the document has it |
| `invented` | filled in, but the document doesn't have it |

Line items are compared row by row, so a skipped row shows up as missed fields and an extra row as invented ones. Numbers compare as numbers, and dates compare as dates. The run also measures:

- **whole-document accuracy**: documents where every field is right;
- **printed mistakes caught**: answer keys can list `_expected_violations`, the rules that should fail because the document itself doesn't add up, and documents where a rule fails for no reason count as false alarms;
- **the review queue**: how many wrong fields it caught, and how many correct fields it queued for nothing;
- **cost per document and per page, latency (mean and p95), and model calls.**

`--out` saves one result per document, a `scores.json` and a readable `report.md` (here is [the current one](evals/runs/gemini-3.1-flash-lite/report.md)). If a run stops (a rate limit, say), running the same command again picks up where it left off.

### Results

Gemini 3.1 Flash-Lite, free tier, on the 20 example invoices: 12 clean ones in four layouts, including two-page invoices with up to 14 line items, and 8 whose printed numbers don't add up.

| | result |
|---|---|
| fields correct | **592 / 592** (100%); 587 exactly as in the key |
| documents fully correct | 20 / 20 |
| printed mistakes flagged by the right rule | **8 / 8**; no false alarms on the 12 clean invoices |
| repairs that changed a printed number | 0 |
| cost (paid-tier price) | $0.0039 per document, $0.0032 per page |
| latency | 7.3 s mean, 17.1 s p95 |

The 5 inexact fields are vendor names that one layout prints in capitals (`MERIDIAN LAB EQUIPMENT`). The model copied them as printed, so they count as `match`.

What this shows, honestly: **these documents are too easy to tell models apart.** Clean, digital, synthetic PDFs are a sanity check, not a benchmark. The repair round never improved an answer here, because the model rarely makes the arithmetic slips it targets. It costs a second call on documents whose numbers don't add up (about $0.006 instead of $0.003), and `--repairs 0` turns it off. The eval harness is the part that carries forward: milestone 4 adds scans and photos, where first-pass errors should show up.

### The regression gate (no API key needed)

Every saved result also records the model's raw replies. `--replay` feeds those replies back in place of a live model and re-runs everything after the model: grounding, rules, the repair decision and scoring. `--baseline` then compares with the saved scores:

```bash
fieldwise eval examples/invoices examples/invoices-with-errors \
  --replay evals/runs/gemini-3.1-flash-lite \
  --baseline evals/runs/gemini-3.1-flash-lite/scores.json
```

CI runs exactly this on every push. If a code change makes the same model replies score worse, the command exits with code 3 and the build fails. Examples: grounding rejects a correct quote, a rule raises a false alarm, the scorer stops matching case. It catches regressions in the code, not in the model. To compare models or prompts, run a fresh `--out` run and pass the old `scores.json` as `--baseline`. `--min-accuracy 0.98` sets an absolute floor.

## Synthetic invoices with an answer key

`fieldwise generate` writes realistic invoices as PDFs, each with a JSON answer key that matches the `invoice` schema exactly. The invoices are random but reproducible (`--seed`), and all companies are invented. They vary the way real invoices do:

- **Four layouts:** a classic table, a European style (`1.234,50`, ISO dates, uppercase vendor), a statement with one line per item, and a two-page tax invoice with 8 to 14 items, the table split across the page break and a discount line.
- **Different labels** for the same field: "Invoice No", "Reference", "Rechnung / Invoice".
- **Different date formats:** `14/03/2026`, `14 Mar 2026`, `March 14, 2026`, `2026-03-14`.
- **Four currencies**, fractional quantities, and optional fields that are sometimes missing (no due date, no tax).

`--errors 0.25` makes a quarter of them contain a printed mistake (a line priced wrong, a wrong subtotal or a typo in the total); the answer key records the values as printed, the kind of mistake and the rule it should make fail.

Because every value is known, accuracy can be measured field by field with no hand labelling. A test generates 12 invoices and checks that every answer-key value can be found in its PDF's text, so the generator and the checker can't drift apart.

## Schemas

The built-in `invoice` schema covers number, dates, vendor, customer, currency, line items, subtotal, discount, tax and total, plus the rules above (`fieldwise schema invoice`). Your own schema is a small, strict subset of JSON Schema:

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

Supported features: `object`, `array`, `string` (with optional `"format": "date"`), `number`, `integer`, `boolean`, plus `description`, `required` and top-level `rules`. Anything else is rejected up front, so a schema never silently means something different from what the model was asked for.

Behind the scenes every value in the schema is wrapped as `{value, page, quote}` before it goes to the model. Each provider uses its native structured-output mechanism: a Gemini response schema, an OpenAI `json_schema` response format, or a Claude forced tool call. Near-misses are normalised (`"1,234.50"` becomes `1234.5`; an unambiguous `"March 4, 2026"` becomes `2026-03-04`), and type problems and missing required fields are reported. A reply that isn't valid JSON is retried once.

## Commands

| command | what it does |
|---|---|
| `fieldwise extract <files> [--schema invoice\|file.json] [--provider gemini\|openai\|claude] [--model M] [--repairs N] [--full] [--out DIR]` | Extract and check; `--full` prints evidence, rules and stats too; `--repairs 0` turns repair off. |
| `fieldwise eval <folders> [--out DIR] [--replay DIR] [--baseline scores.json] [--max-drop 0.005] [--min-accuracy F] [--limit N] [--fresh]` | Score extraction against answer keys; exits 3 on a regression. Also takes `--schema`, `--provider`, `--model`, `--repairs`. |
| `fieldwise generate --out DIR [--count N] [--seed S] [--errors F]` | Synthetic invoices with answer keys; `--errors` adds printed mistakes. |
| `fieldwise schema [name]` | List built-in schemas or print one. |

## Roadmap

- [x] **M1 Core extraction**: schema subset, evidence for every field, grounding checks, Gemini/OpenAI/Claude structured output, synthetic invoice generator, CLI, tests, CI
- [x] **M2 Validation and repair**: business rules in the schema (sums, per-row products, date order), a targeted repair round that can't make results worse, "document doesn't add up" detection, invoices with printed mistakes
- [x] **M3 Field-level evals**: exact and normalised match per field, whole-document accuracy, printed-mistake detection, review-queue quality, cost per page, record and replay, CI regression gate
- [ ] **M4 Scans and photos**: OCR route vs vision-model route, on public receipt and form datasets
- [ ] **M5 Confidence and review**: check that confidence means something, plus a review page where corrections become new test data
- [ ] **M6 Service**: batch API, CSV/Excel export, Docker, demo
- [ ] **M7 Benchmarks**: models × routes × prompts on accuracy, cost and speed

## Development

```bash
pip install -e ".[dev]"
ruff check src tests
pytest -q          # 79 offline tests, no API key needed
```

## License

MIT
