# fieldwise

**Pull structured data out of documents, scans and photos, with evidence for every field.**

[![CI](https://github.com/Sabir-developer-hub/fieldwise/actions/workflows/ci.yml/badge.svg)](https://github.com/Sabir-developer-hub/fieldwise/actions/workflows/ci.yml)

![A phone photo of an invoice and the fields fieldwise extracted from it, each with the text it was read from and a confidence](docs/card.png)

> Status: all 7 milestones done. See the roadmap below, and [the benchmarks](evals/BENCHMARKS.md).

Give fieldwise a PDF, a scan or a photo and a schema (or use the built-in invoice schema), and it returns clean JSON. Every value comes with the **page and exact text it was read from**, and fieldwise checks that text against the document before you see the result. It also checks that the numbers agree with each other (line items add up to the subtotal, and so on). Values it cannot verify are flagged for review instead of silently passing as correct.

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
| `fuzzy` | the same, on a scan or photo, where the quote matches the OCR text only approximately (see below) |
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
pip install -e ".[gemini,synth,scans]"   # or .[openai] / .[claude]; scans = OCR for images
copy .env.example .env              # then add your key (see above)

fieldwise extract examples/invoices/invoice-001.pdf
fieldwise extract examples/photos/invoice-003.jpg           # a phone photo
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
- A repaired answer replaces the first one **only if it has fewer issues**, and every value it dropped counts as an issue. Without that rule, emptying a field whose quote didn't check out would "fix" it by deleting data. The scan evals caught exactly that (see below).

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

## Scans and photos

A scan or photo has no text layer, so fieldwise needs another way to read it. There are three **routes**, chosen with `--route`:

| route | what the model sees | quotes are checked against |
|---|---|---|
| `ocr` | text read from the image by local OCR | the OCR text |
| `vision` | the page images | the OCR text |
| `hybrid` | the page images plus the OCR text | the OCR text |

The default, `auto`, uses the text layer when a PDF has one and **`vision`** otherwise, because vision won the comparison below. OCR runs locally and free with [RapidOCR](https://github.com/RapidAI/RapidOCR); its models come inside the pip package, so nothing else is downloaded. OCR text is always produced, even on the vision route, so a vision model's quotes are still checked against something on the page.

OCR makes mistakes: "£25.87" becomes "f25.87", spaces disappear, "TI" becomes "Tl". So on scans, a quote that isn't found exactly can still match the OCR text approximately. That field is marked `fuzzy`, not `ok`. **Digits must match exactly**, so "lot 3" never matches "lot 9", and a number the OCR read differently goes to review instead.

### Results: three routes, same invoices

`fieldwise generate --look scan` and `--look photo` turn the 12 example invoices into **scans** (grayscale, 150 dpi, skewed, speckled, JPEG-compressed, image-only PDFs) and **phone photos** (perspective, on a desk, uneven light, warm paper). The answer keys are identical to the digital versions in `examples/invoices`, where the text route scores 100%. Gemini 3.1 Flash-Lite, free tier:

| | `ocr` | `vision` | `hybrid` |
|---|---|---|---|
| fields correct, scans | 78.6% | **100%** | 100% |
| fields correct, photos | 79.5% | **100%** | 100% |
| documents fully correct, scans / photos | 0 / 0 | **12 / 12** | 12 / 12 |
| cost per page, scans / photos | $0.0024 / $0.0034 | $0.0030 / $0.0034 | $0.0032 / $0.0035 |
| mean latency, scans / photos | 5.1 s / 6.8 s | 12.6 s / 15.1 s | 12.4 s / 15.2 s |

Full reports: [evals/runs/routes](evals/runs/routes). One run per cell, so small differences are noise: across three runs on each set, hybrid scored between 97.5% and 100%, while vision scored 100% in all four of its runs.

What this shows:

- **For this model, sending the image wins.** Vision was perfect on every run, costs about the same as OCR text, and needs no extra input. That's why `auto` uses it. OCR is cheaper and faster on scans, but gets a fifth of the fields wrong.
- **The OCR route fails mostly on lost spaces.** The bundled OCR model often drops the space between English words (`RavenwoodAnalytics`). The model copies that faithfully, and it counts as wrong, because that is what would end up in a database. Numbers survived: totals, tax and unit prices were right on every route. A stronger OCR engine would narrow the gap, and the route is where you'd plug one in.
- **Giving the model both images and OCR text didn't help.** In two of three runs, hybrid copied OCR garble ("Websit mockups, er page") into a value on one invoice, despite being told to trust the image.

**Bugs these evals found and fixed:**

1. **Repair could win by deleting data.** OCR squashes dates (`5May2026`), so a correctly read date failed grounding. In the repair round the model emptied the field, an empty field isn't an issue, and the answer with fewer correct values won. Accepted repairs on the OCR route lowered correct fields from 274 to 245 in the first runs. The fix: dropped values now count against a repair, and dates are recognised in squashed OCR text. OCR-route accuracy rose from 76.1% to 78.6% on scans and from 73.6% to 79.5% on photos, and fewer repair calls were needed.
2. **Repair could copy OCR mistakes.** On the hybrid route, a repair round "fixed" ungrounded descriptions by copying the garbled OCR text, so its quotes would match (51 → 42 correct fields on one photo). The repair prompt for image routes now says the OCR text can be wrong and the image wins. In the re-run no repair round happened, so this fix is covered by a test but not yet confirmed live.

On the other side, a repair round on the vision route took one scan from 14 to 23 correct fields.

**A limit these evals found:** grounding can't catch an error that is already in the OCR text. If OCR reads `RavenwoodAnalytics` and the model copies it, the quote is genuinely "on the page", so the field passes. On the OCR route only 0 of 76 wrong fields (scans) and 5 of 73 (photos) reached the review queue. [Confidence scores](#confidence-and-review) fixed most of that.

These are synthetic scans and photos: closer to real life than digital PDFs, but still a lab test.

## Confidence and review

Every field gets a **confidence score** from 0 to 1, built from evidence fieldwise already has, with no extra model calls:

| signal | effect |
|---|---|
| grounding | `ok` 1.0, `fuzzy` 0.75 × how well the quote matched, unverifiable 0.2–0.3 |
| a failed business rule | halved, unless every value in it was verified (then the document is what's wrong) |
| OCR damage, on scans and photos | halved for text that looks like OCR output rather than print: words run together (`RavenwoodAnalytics`), no space after a comma or full stop, a number run into a word, long runs of capitals |
| left empty | 0.9: nothing on a page proves a field is absent |
| missing required value, wrong type | 0 |

Fields below 0.7, and every field in a failed rule, go to the **review queue**. Each field carries its score and the main reason for it (`"why": "looks like OCR damage: words run together"`).

### Does confidence mean anything?

`fieldwise eval` now measures that on every run: accuracy per confidence band, AUROC (the chance a correct field scores higher than a wrong one; 0.5 is a coin flip), and how many wrong fields each review threshold catches for how much review work. On the OCR route, where the errors are:

| | wrong fields caught by review | fields reviewed | AUROC |
|---|---|---|---|
| before confidence, scans / photos | 0 of 76 / 5 of 73 | | |
| scans (used to design the signals) | 67 of 76 | 75 of 356 | 0.91 |
| photos (used to design the signals) | 60 of 73 | 84 of 356 | 0.85 |
| **held-out scans** | **39 of 45** | 43 of 228 | **0.92** |
| **held-out photos** | **38 of 44** | 63 of 228 | **0.84** |

I designed the OCR-damage signals by looking at the scan and photo errors, so those first two rows flatter them. The held-out rows are the honest test: 8 new scans and 8 new photos (`examples/*-heldout`, seed 4242), run live after the scoring code was frozen. There the queue caught 77 of 89 wrong fields (86%), while sending 19–28% of all fields to review.

What the held-out queue still missed: lowercase words run together (`Calibrationservice`), look-alike characters (`lronbridge Robotics`, `T1/2026/621` for `TI/2026/621`), a shorter run of capitals, and one missed quantity. On the vision route, which made no errors, 5–12 correct fields per set still went to review, because the OCR text couldn't confirm their quotes. That's the cost of checking a vision model's answers against noisy OCR.

### The review page

```bash
fieldwise extract invoices/*.pdf --out results/
fieldwise review results/ --save-to reviewed/     # opens http://127.0.0.1:8765
fieldwise eval reviewed/                          # your corrections are now an eval set
```

A local page (Python standard library only, bound to 127.0.0.1) lists documents with the number of fields to check. Each shows the page image next to its queued fields, with the confidence, the quote and the reason. Correct what's wrong and save: the corrected data becomes an **answer key** beside a copy of the document, with a note of what changed. That's how real documents become test data. Saving makes the document test data, so check every field, not just the queued ones: unqueued errors would go into the answer key too.

## Service, API and export

```bash
pip install -e ".[gemini,scans,service]"
fieldwise serve --data data/        # http://127.0.0.1:8000, interactive API docs at /docs
```

![The upload page with a finished batch: a digital PDF, a scan and a photo](docs/service.jpg)

| endpoint | what it does |
|---|---|
| `POST /extract` | one file (`file`, plus optional `schema`, `route`, `repairs`) → its result, with evidence and confidence for every field |
| `POST /jobs` | several files → a job id (202); they're processed in the background |
| `GET /jobs/{id}` | progress, then every document's result |
| `GET /jobs/{id}/export.xlsx` | an Excel workbook: documents, line items, review queue |
| `GET /jobs/{id}/export.csv`, `/line_items.csv`, `/review.csv` | the same tables as CSV |
| `GET /schemas`, `GET /health`, `GET /` | built-in schemas, a health check, and a small upload page |

```bash
curl -F files=@a.pdf -F files=@b.jpg http://127.0.0.1:8000/jobs          # {"id": "…", "status": "queued"}
curl http://127.0.0.1:8000/jobs/<id>                                      # progress, then results
curl -o out.xlsx http://127.0.0.1:8000/jobs/<id>/export.xlsx
```

- **Jobs are saved to disk** under `--data`: the uploaded documents and one result per document. They survive a restart, and `fieldwise review data/jobs/<id>/results` opens a finished job in the review page.
- **One bad document never stops a batch.** It's marked `failed` with the reason, and the export shows it in an `error` column.
- **Set `FIELDWISE_API_TOKEN`** to require `Authorization: Bearer <token>` on every call except `/health`. Uploads are limited to 20 MB each and 50 per job. File names are sanitised, and job ids are checked before they touch the disk.
- API responses leave out the raw model replies and OCR text; those stay on disk for replay.

The same tables come from the command line: `fieldwise export results/ --out invoices.xlsx` (or `.csv`, which writes one file per table). Excel needs `pip install "fieldwise[export]"`.

### Docker

```bash
docker build -t fieldwise .
docker run -p 8000:8000 --env-file .env -v fieldwise-data:/data fieldwise
```

The image includes the local OCR, runs as a non-root user and has a health check. CI builds it on every push, starts it, and checks that it answers.

## Benchmarks

`python scripts/benchmark.py` builds [evals/BENCHMARKS.md](evals/BENCHMARKS.md) from the saved eval runs. It compares models, routes, and runs with and without the repair round. The no-repair rows cost nothing to produce: replaying a run with `--repairs 0` feeds the recorded first answers through the current code. What the benchmarks show:

- **On images, the route matters more than the model.** Vision scores 100% on the held-out scans and photos with both models that finished a vision run, the cheapest included. OCR scores about 80% with both models tried, because once the OCR has dropped a space or misread a digit, no model can recover it from the text.
- **The cheapest model is enough here.** Gemini 3.1 Flash-Lite with vision matched the larger model at about $0.002–0.003 a page and 6–10 s a document. The larger model took 29–61 s.
- **The repair round rarely changes the result on these sets.** It made one OCR field right on the photos (80.3% to 80.7%) and raised the review queue's AUROC from 0.79 to 0.84, for about twice the cost. On clean documents it changes nothing and costs about 50% more. Even on the invoices with printed mistakes, all 8 were caught with repair off. Leaving it on by default is worth revisiting.
- **Model names drift.** Requests for `gemini-3.5-flash` were answered by a model reporting itself as `gemini-3.6-flash`. The table shows both names. Cost is shown as n/a, because that name has no published price in `pricing.py` and fieldwise doesn't guess.
- **Some runs didn't finish.** Four Gemini 3.5 Flash-Lite runs stopped on repeated 503 "high demand" errors from Gemini over several hours. Each call is already retried three times. They're listed as unfinished, with how far each got, and resume where they stopped.

## Synthetic invoices with an answer key

`fieldwise generate` writes realistic invoices as PDFs, each with a JSON answer key that matches the `invoice` schema exactly. The invoices are random but reproducible (`--seed`), and all companies are invented. They vary the way real invoices do:

- **Four layouts:** a classic table, a European style (`1.234,50`, ISO dates, uppercase vendor), a statement with one line per item, and a two-page tax invoice with 8 to 14 items, the table split across the page break and a discount line.
- **Different labels** for the same field: "Invoice No", "Reference", "Rechnung / Invoice".
- **Different date formats:** `14/03/2026`, `14 Mar 2026`, `March 14, 2026`, `2026-03-14`.
- **Four currencies**, fractional quantities, and optional fields that are sometimes missing (no due date, no tax).

`--look scan` or `--look photo` turns each invoice into a scanned, image-only PDF or a phone photo (a JPEG, or a PDF of photos for two-page invoices), with the same answer key. `--errors 0.25` makes a quarter of them contain a printed mistake (a line priced wrong, a wrong subtotal or a typo in the total); the answer key records the values as printed, the kind of mistake and the rule it should make fail.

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
| `fieldwise extract <files> [--schema invoice\|file.json] [--provider gemini\|openai\|claude] [--model M] [--route auto\|text\|ocr\|vision\|hybrid] [--repairs N] [--full] [--out DIR]` | Extract and check PDFs, images (.jpg, .png, .tif, .webp), .txt or .md; `--full` prints evidence, rules and stats too; `--repairs 0` turns repair off. |
| `fieldwise eval <folders> [--out DIR] [--replay DIR] [--baseline scores.json] [--max-drop 0.005] [--min-accuracy F] [--limit N] [--fresh]` | Score extraction against answer keys; exits 3 on a regression. Also takes `--schema`, `--provider`, `--model`, `--route`, `--repairs`. |
| `fieldwise review <results> [--save-to DIR] [--docs DIR] [--port N] [--no-browser]` | Local review page for low-confidence fields; saved corrections become answer keys. |
| `fieldwise serve [--host H] [--port N] [--data DIR] [--workers N]` | The HTTP service: single and batch extraction, job storage, CSV/Excel downloads, upload page. |
| `fieldwise export <results> --out FILE.xlsx\|FILE.csv` | Results as Excel or CSV tables: documents, line items, review queue. |
| `fieldwise generate --out DIR [--count N] [--seed S] [--errors F] [--look pdf\|scan\|photo]` | Synthetic invoices with answer keys; `--errors` adds printed mistakes, `--look` makes scans or photos. |
| `fieldwise schema [name]` | List built-in schemas or print one. |

## Roadmap

- [x] **M1 Core extraction**: schema subset, evidence for every field, grounding checks, Gemini/OpenAI/Claude structured output, synthetic invoice generator, CLI, tests, CI
- [x] **M2 Validation and repair**: business rules in the schema (sums, per-row products, date order), a targeted repair round that can't make results worse, "document doesn't add up" detection, invoices with printed mistakes
- [x] **M3 Field-level evals**: exact and normalised match per field, whole-document accuracy, printed-mistake detection, review-queue quality, cost per page, record and replay, CI regression gate
- [x] **M4 Scans and photos**: OCR, vision and hybrid routes compared on synthetic scans and photos, local OCR, approximate grounding against OCR text, image input for all three providers
- [x] **M5 Confidence and review**: per-field confidence from evidence signals, calibration in every eval (bands, AUROC, review curve) with a held-out check, a local review page where corrections become answer keys
- [x] **M6 Service**: HTTP API with background batch jobs saved to disk, CSV/Excel export, optional API token, upload page, Docker image checked in CI
- [x] **M7 Benchmarks**: models × routes × repair on accuracy, review quality, cost and speed (`scripts/benchmark.py`, [evals/BENCHMARKS.md](evals/BENCHMARKS.md))

## Development

```bash
pip install -e ".[dev]"
ruff check src tests
pytest -q          # 134 offline tests, no API key needed (OCR tests run the real local OCR)
```

## License

MIT
