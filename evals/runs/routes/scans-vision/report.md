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
| Review queue | 6 fields, 6 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 1 |
| Cost | $0.0456 total, $0.0038 per document, $0.0030 per page |
| Latency | 12.6s mean, 22.45s p95 |
| Model calls | 16 |

Outcomes: exact 334, match 4, empty 18, wrong 0, missed 0, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **n/a (no wrong fields)**

| Confidence | Fields | Correct |
|---|---|---|
| 0.0-0.5 | 5 | 5 (100%) |
| 0.5-0.7 | 1 | 1 (100%) |
| 0.7-0.9 | 10 | 10 (100%) |
| 0.9-1.0 | 18 | 18 (100%) |
| 1.0 | 322 | 322 (100%) |

Review queue at each threshold (0 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 5 of 356 | 0 of 0 |
| 0.7 | 6 of 356 | 0 of 0 |
| 0.8 | 16 of 356 | 0 of 0 |
| 0.95 | 34 of 356 | 0 of 0 |
| 1.0 | 34 of 356 | 0 of 0 |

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
| scans/invoice-001 | 23/23 | — | $0.00194 | 4.8s |
| scans/invoice-002 | 23/23 | — | $0.00193 | 4.1s |
| scans/invoice-003 | 19/19 | — | $0.00186 | 5.3s |
| scans/invoice-004 | 47/47 | — | $0.00388 | 6.5s |
| scans/invoice-005 | 19/19 | — | $0.00166 | 20.8s |
| scans/invoice-006 | 23/23 | — | $0.00183 | 15.2s |
| scans/invoice-007 | 27/27 | — | $0.00613 | 20.7s |
| scans/invoice-008 | 51/51 | — | $0.00805 | 22.4s |
| scans/invoice-009 | 23/23 | — | $0.00191 | 8.4s |
| scans/invoice-010 | 23/23 | — | $0.00438 | 18.2s |
| scans/invoice-011 | 19/19 | — | $0.00181 | 4.3s |
| scans/invoice-012 | 59/59 | — | $0.01021 | 20.3s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| scans/invoice-002 | vendor_name | match | `"Kestrel Office Supply"` | `"KESTREL OFFICE SUPPLY"` | no |
| scans/invoice-006 | vendor_name | match | `"Bluegate Logistics Ltd"` | `"BLUEGATE LOGISTICS LTD"` | no |
| scans/invoice-010 | vendor_name | match | `"Saffron Print House"` | `"SAFFRON PRINT HOUSE"` | no |
| scans/invoice-010 | vendor_address | match | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot 14, I-9/2 | Islamabad 44000 | Pakistan"` | yes |
