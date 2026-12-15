# fieldwise eval: gemini-3.1-flash-lite, 8 documents

| Metric | Result |
|---|---|
| Documents | 8 (10 pages) |
| Fields correct | **100.0%** (228/228) |
| Fields exactly as in the key | 99.1% |
| Fields the document has, found correctly | 100.0% |
| Documents fully correct | 8/8 |
| Documents with a false rule alarm | 0 |
| Wrong fields sent to review | 0/0 |
| Review queue | 5 fields, 5 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 0 |
| Cost | $0.0288 total, $0.0036 per document, $0.0029 per page |
| Latency | 10.09s mean, 30.05s p95 |
| Model calls | 10 |

Outcomes: exact 217, match 2, empty 9, wrong 0, missed 0, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **n/a (no wrong fields)**

| Confidence | Fields | Correct |
|---|---|---|
| 0.0-0.5 | 5 | 5 (100%) |
| 0.7-0.9 | 3 | 3 (100%) |
| 0.9-1.0 | 9 | 9 (100%) |
| 1.0 | 211 | 211 (100%) |

Review queue at each threshold (0 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 5 of 228 | 0 of 0 |
| 0.7 | 5 of 228 | 0 of 0 |
| 0.8 | 8 of 228 | 0 of 0 |
| 0.95 | 17 of 228 | 0 of 0 |
| 1.0 | 17 of 228 | 0 of 0 |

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
| vendor_address | 8/8 | 8/8 |
| vendor_name | 8/8 | 6/8 |

## By document

| Document | Correct | Rules failed | Cost | Time |
|---|---|---|---|---|
| scans-heldout/invoice-001 | 23/23 | — | $0.00190 | 5.2s |
| scans-heldout/invoice-002 | 19/19 | — | $0.00169 | 4.2s |
| scans-heldout/invoice-003 | 23/23 | — | $0.00230 | 5.7s |
| scans-heldout/invoice-004 | 43/43 | — | $0.00759 | 30.1s |
| scans-heldout/invoice-005 | 27/27 | — | $0.00214 | 5.5s |
| scans-heldout/invoice-006 | 15/15 | — | $0.00139 | 6.0s |
| scans-heldout/invoice-007 | 23/23 | — | $0.00228 | 6.2s |
| scans-heldout/invoice-008 | 55/55 | — | $0.00955 | 17.8s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| scans-heldout/invoice-002 | vendor_name | match | `"Quartzline Software Inc."` | `"QUARTZLINE SOFTWARE INC."` | no |
| scans-heldout/invoice-006 | vendor_name | match | `"Kestrel Office Supply"` | `"KESTREL OFFICE SUPPLY"` | no |
