# fieldwise eval: gemini-3.1-flash-lite, 8 documents

| Metric | Result |
|---|---|
| Documents | 8 (10 pages) |
| Fields correct | **100.0%** (228/228) |
| Fields exactly as in the key | 98.7% |
| Fields the document has, found correctly | 100.0% |
| Documents fully correct | 8/8 |
| Documents with a false rule alarm | 0 |
| Wrong fields sent to review | 0/0 |
| Review queue | 12 fields, 12 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 0 |
| Cost | $0.0305 total, $0.0038 per document, $0.0030 per page |
| Latency | 8.39s mean, 14.66s p95 |
| Model calls | 11 |

Outcomes: exact 216, match 3, empty 9, wrong 0, missed 0, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **n/a (no wrong fields)**

| Confidence | Fields | Correct |
|---|---|---|
| 0.0-0.5 | 9 | 9 (100%) |
| 0.5-0.7 | 3 | 3 (100%) |
| 0.7-0.9 | 6 | 6 (100%) |
| 0.9-1.0 | 9 | 9 (100%) |
| 1.0 | 201 | 201 (100%) |

Review queue at each threshold (0 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 9 of 228 | 0 of 0 |
| 0.7 | 12 of 228 | 0 of 0 |
| 0.8 | 18 of 228 | 0 of 0 |
| 0.95 | 27 of 228 | 0 of 0 |
| 1.0 | 27 of 228 | 0 of 0 |

## By field

| Field | Correct | Exact |
|---|---|---|
| currency | 8/8 | 8/8 |
| customer_name | 8/8 | 8/8 |
| discount | 8/8 | 8/8 |
| due_date | 8/8 | 8/8 |
| invoice_date | 8/8 | 8/8 |
| invoice_number | 8/8 | 8/8 |
| line_items[].amount | 35/35 | 35/35 |
| line_items[].description | 35/35 | 35/35 |
| line_items[].quantity | 35/35 | 35/35 |
| line_items[].unit_price | 35/35 | 35/35 |
| subtotal | 8/8 | 8/8 |
| tax | 8/8 | 8/8 |
| total | 8/8 | 8/8 |
| vendor_address | 8/8 | 7/8 |
| vendor_name | 8/8 | 6/8 |

## By document

| Document | Correct | Rules failed | Cost | Time |
|---|---|---|---|---|
| photos-heldout/invoice-001 | 23/23 | — | $0.00189 | 5.3s |
| photos-heldout/invoice-002 | 19/19 | — | $0.00168 | 5.9s |
| photos-heldout/invoice-003 | 23/23 | — | $0.00415 | 8.9s |
| photos-heldout/invoice-004 | 43/43 | — | $0.00757 | 14.5s |
| photos-heldout/invoice-005 | 27/27 | — | $0.00213 | 5.4s |
| photos-heldout/invoice-006 | 15/15 | — | $0.00139 | 7.1s |
| photos-heldout/invoice-007 | 23/23 | — | $0.00226 | 5.4s |
| photos-heldout/invoice-008 | 55/55 | — | $0.00940 | 14.7s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| photos-heldout/invoice-002 | vendor_name | match | `"Quartzline Software Inc."` | `"QUARTZLINE SOFTWARE INC."` | no |
| photos-heldout/invoice-002 | vendor_address | match | `"2200 Cedar Avenue, Suite 400, Austin, TX 78701, USA"` | `"2200 Cedar Avenue, Suite 400 | Austin, TX 78701 | USA"` | no |
| photos-heldout/invoice-006 | vendor_name | match | `"Kestrel Office Supply"` | `"KESTREL OFFICE SUPPLY"` | no |
