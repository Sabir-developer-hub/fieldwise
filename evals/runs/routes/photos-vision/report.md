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
| Review queue | 11 fields, 11 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 0 |
| Cost | $0.0508 total, $0.0042 per document, $0.0034 per page |
| Latency | 15.12s mean, 83.52s p95 |
| Model calls | 18 |

Outcomes: exact 334, match 4, empty 18, wrong 0, missed 0, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **n/a (no wrong fields)**

| Confidence | Fields | Correct |
|---|---|---|
| 0.0-0.5 | 10 | 10 (100%) |
| 0.5-0.7 | 1 | 1 (100%) |
| 0.7-0.9 | 14 | 14 (100%) |
| 0.9-1.0 | 18 | 18 (100%) |
| 1.0 | 313 | 313 (100%) |

Review queue at each threshold (0 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 10 of 356 | 0 of 0 |
| 0.7 | 11 of 356 | 0 of 0 |
| 0.8 | 25 of 356 | 0 of 0 |
| 0.95 | 43 of 356 | 0 of 0 |
| 1.0 | 43 of 356 | 0 of 0 |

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
| photos/invoice-001 | 23/23 | — | $0.00194 | 4.4s |
| photos/invoice-002 | 23/23 | — | $0.00192 | 3.4s |
| photos/invoice-003 | 19/19 | — | $0.00402 | 6.9s |
| photos/invoice-004 | 47/47 | — | $0.00771 | 13.3s |
| photos/invoice-005 | 19/19 | — | $0.00165 | 2.8s |
| photos/invoice-006 | 23/23 | — | $0.00183 | 3.5s |
| photos/invoice-007 | 27/27 | — | $0.00612 | 11.9s |
| photos/invoice-008 | 51/51 | — | $0.00805 | 83.5s |
| photos/invoice-009 | 23/23 | — | $0.00190 | 4.7s |
| photos/invoice-010 | 23/23 | — | $0.00426 | 10.1s |
| photos/invoice-011 | 19/19 | — | $0.00181 | 10.8s |
| photos/invoice-012 | 59/59 | — | $0.00956 | 26.1s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| photos/invoice-002 | vendor_name | match | `"Kestrel Office Supply"` | `"KESTREL OFFICE SUPPLY"` | no |
| photos/invoice-006 | vendor_name | match | `"Bluegate Logistics Ltd"` | `"BLUEGATE LOGISTICS LTD"` | no |
| photos/invoice-010 | vendor_name | match | `"Saffron Print House"` | `"SAFFRON PRINT HOUSE"` | no |
| photos/invoice-010 | vendor_address | match | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot 14, I-9/2 | Islamabad 44000 | Pakistan"` | yes |
