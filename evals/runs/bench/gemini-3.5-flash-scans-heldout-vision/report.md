# fieldwise eval: gemini-3.5-flash, 8 documents

| Metric | Result |
|---|---|
| Documents | 8 (10 pages) |
| Fields correct | **100.0%** (228/228) |
| Fields exactly as in the key | 98.7% |
| Fields the document has, found correctly | 100.0% |
| Documents fully correct | 8/8 |
| Documents with a false rule alarm | 0 |
| Wrong fields sent to review | 0/0 |
| Review queue | 8 fields, 8 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 2 |
| Cost | n/a total, n/a per document, n/a per page |
| Latency | 61.06s mean, 138.75s p95 |
| Model calls | 12 |

Outcomes: exact 216, match 3, empty 9, wrong 0, missed 0, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **n/a (no wrong fields)**

| Confidence | Fields | Correct |
|---|---|---|
| 0.0-0.5 | 8 | 8 (100%) |
| 0.7-0.9 | 6 | 6 (100%) |
| 0.9-1.0 | 9 | 9 (100%) |
| 1.0 | 205 | 205 (100%) |

Review queue at each threshold (0 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 8 of 228 | 0 of 0 |
| 0.7 | 8 of 228 | 0 of 0 |
| 0.8 | 14 of 228 | 0 of 0 |
| 0.95 | 23 of 228 | 0 of 0 |
| 1.0 | 23 of 228 | 0 of 0 |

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
| scans-heldout/invoice-001 | 23/23 | — | n/a | 22.6s |
| scans-heldout/invoice-002 | 19/19 | — | n/a | 10.8s |
| scans-heldout/invoice-003 | 23/23 | — | n/a | 84.9s |
| scans-heldout/invoice-004 | 43/43 | — | n/a | 138.8s |
| scans-heldout/invoice-005 | 27/27 | — | n/a | 47.3s |
| scans-heldout/invoice-006 | 15/15 | — | n/a | 23.7s |
| scans-heldout/invoice-007 | 23/23 | — | n/a | 34.1s |
| scans-heldout/invoice-008 | 55/55 | — | n/a | 126.3s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| scans-heldout/invoice-002 | vendor_name | match | `"Quartzline Software Inc."` | `"QUARTZLINE SOFTWARE INC."` | no |
| scans-heldout/invoice-006 | vendor_name | match | `"Kestrel Office Supply"` | `"KESTREL OFFICE SUPPLY"` | no |
| scans-heldout/invoice-006 | vendor_address | match | `"41 Larkspur Road, Leeds LS2 7HD, United Kingdom"` | `"41 Larkspur Road | Leeds LS2 7HD | United Kingdom"` | no |
