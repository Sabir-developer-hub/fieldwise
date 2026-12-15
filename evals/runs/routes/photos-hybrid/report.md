# fieldwise eval: gemini-3.1-flash-lite, 12 documents

| Metric | Result |
|---|---|
| Documents | 12 (15 pages) |
| Fields correct | **100.0%** (356/356) |
| Fields exactly as in the key | 98.9% |
| Fields the document has, found correctly | 100.0% |
| Documents fully correct | 12/12 |
| Documents with a false rule alarm | 0 |
| Wrong fields sent to review | 0/0 |
| Review queue | 12 fields, 12 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 0 |
| Cost | $0.0525 total, $0.0044 per document, $0.0035 per page |
| Latency | 15.2s mean, 66.58s p95 |
| Model calls | 19 |

Outcomes: exact 334, match 4, empty 18, wrong 0, missed 0, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **n/a (no wrong fields)**

| Confidence | Fields | Correct |
|---|---|---|
| 0.0-0.5 | 11 | 11 (100%) |
| 0.5-0.7 | 1 | 1 (100%) |
| 0.7-0.9 | 11 | 11 (100%) |
| 0.9-1.0 | 18 | 18 (100%) |
| 1.0 | 315 | 315 (100%) |

Review queue at each threshold (0 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 11 of 356 | 0 of 0 |
| 0.7 | 12 of 356 | 0 of 0 |
| 0.8 | 23 of 356 | 0 of 0 |
| 0.95 | 41 of 356 | 0 of 0 |
| 1.0 | 41 of 356 | 0 of 0 |

## By field

| Field | Correct | Exact |
|---|---|---|
| currency | 12/12 | 12/12 |
| customer_name | 12/12 | 12/12 |
| discount | 12/12 | 12/12 |
| due_date | 12/12 | 12/12 |
| invoice_date | 12/12 | 12/12 |
| invoice_number | 12/12 | 12/12 |
| line_items[].amount | 56/56 | 56/56 |
| line_items[].description | 56/56 | 56/56 |
| line_items[].quantity | 56/56 | 56/56 |
| line_items[].unit_price | 56/56 | 56/56 |
| subtotal | 12/12 | 12/12 |
| tax | 12/12 | 12/12 |
| total | 12/12 | 12/12 |
| vendor_address | 12/12 | 11/12 |
| vendor_name | 12/12 | 9/12 |

## By document

| Document | Correct | Rules failed | Cost | Time |
|---|---|---|---|---|
| photos/invoice-001 | 23/23 | — | $0.00200 | 4.1s |
| photos/invoice-002 | 23/23 | — | $0.00198 | 6.4s |
| photos/invoice-003 | 19/19 | — | $0.00413 | 9.0s |
| photos/invoice-004 | 47/47 | — | $0.00794 | 19.3s |
| photos/invoice-005 | 19/19 | — | $0.00170 | 14.1s |
| photos/invoice-006 | 23/23 | — | $0.00188 | 13.8s |
| photos/invoice-007 | 27/27 | — | $0.00503 | 13.8s |
| photos/invoice-008 | 51/51 | — | $0.00826 | 14.3s |
| photos/invoice-009 | 23/23 | — | $0.00196 | 6.7s |
| photos/invoice-010 | 23/23 | — | $0.00417 | 7.2s |
| photos/invoice-011 | 19/19 | — | $0.00357 | 7.0s |
| photos/invoice-012 | 59/59 | — | $0.00984 | 66.6s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| photos/invoice-002 | vendor_name | match | `"Kestrel Office Supply"` | `"KESTREL OFFICE SUPPLY"` | no |
| photos/invoice-006 | vendor_name | match | `"Bluegate Logistics Ltd"` | `"BLUEGATE LOGISTICS LTD"` | no |
| photos/invoice-010 | vendor_name | match | `"Saffron Print House"` | `"SAFFRON PRINT HOUSE"` | no |
| photos/invoice-010 | vendor_address | match | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot 14, I-9/2 | Islamabad 44000 | Pakistan"` | yes |
