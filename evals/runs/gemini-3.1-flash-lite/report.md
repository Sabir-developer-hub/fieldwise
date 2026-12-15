# fieldwise eval: gemini-3.1-flash-lite, 20 documents

| Metric | Result |
|---|---|
| Documents | 20 (25 pages) |
| Fields correct | **100.0%** (592/592) |
| Fields exactly as in the key | 99.2% |
| Fields the document has, found correctly | 100.0% |
| Documents fully correct | 20/20 |
| Printed mistakes flagged by the right rule | 8/8 |
| Documents with a false rule alarm | 0 |
| Wrong fields sent to review | 0/0 |
| Review queue | 32 fields, 32 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 0 |
| Cost | $0.0790 total, $0.0039 per document, $0.0032 per page |
| Latency | 7.34s mean, 17.06s p95 |
| Model calls | 28 |

Outcomes: exact 561, match 5, empty 26, wrong 0, missed 0, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **n/a (no wrong fields)**

| Confidence | Fields | Correct |
|---|---|---|
| 0.9-1.0 | 26 | 26 (100%) |
| 1.0 | 566 | 566 (100%) |

Review queue at each threshold (0 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 0 of 592 | 0 of 0 |
| 0.7 | 0 of 592 | 0 of 0 |
| 0.8 | 0 of 592 | 0 of 0 |
| 0.95 | 26 of 592 | 0 of 0 |
| 1.0 | 26 of 592 | 0 of 0 |

## By field

| Field | Correct | Exact |
|---|---|---|
| currency | 20/20 | 20/20 |
| customer_name | 20/20 | 20/20 |
| discount | 20/20 | 20/20 |
| due_date | 20/20 | 20/20 |
| invoice_date | 20/20 | 20/20 |
| invoice_number | 20/20 | 20/20 |
| line_items[].amount | 93/93 | 93/93 |
| line_items[].description | 93/93 | 93/93 |
| line_items[].quantity | 93/93 | 93/93 |
| line_items[].unit_price | 93/93 | 93/93 |
| subtotal | 20/20 | 20/20 |
| tax | 20/20 | 20/20 |
| total | 20/20 | 20/20 |
| vendor_address | 20/20 | 20/20 |
| vendor_name | 20/20 | 15/20 |

## By document

| Document | Correct | Rules failed | Cost | Time |
|---|---|---|---|---|
| invoices/invoice-001 | 23/23 | — | $0.00205 | 11.6s |
| invoices/invoice-002 | 23/23 | — | $0.00177 | 4.2s |
| invoices/invoice-003 | 19/19 | — | $0.00162 | 9.7s |
| invoices/invoice-004 | 47/47 | — | $0.00453 | 6.4s |
| invoices/invoice-005 | 19/19 | — | $0.00141 | 3.0s |
| invoices/invoice-006 | 23/23 | — | $0.00166 | 2.9s |
| invoices/invoice-007 | 27/27 | — | $0.00262 | 4.4s |
| invoices/invoice-008 | 51/51 | — | $0.00471 | 6.9s |
| invoices/invoice-009 | 23/23 | — | $0.00166 | 2.8s |
| invoices/invoice-010 | 23/23 | — | $0.00176 | 2.7s |
| invoices/invoice-011 | 19/19 | — | $0.00157 | 2.7s |
| invoices/invoice-012 | 59/59 | — | $0.00588 | 8.2s |
| invoices-with-errors/invoice-001 | 19/19 | subtotal - discount + tax = total (expected) | $0.00311 | 5.9s |
| invoices-with-errors/invoice-002 | 23/23 | subtotal - discount + tax = total (expected) | $0.00410 | 6.1s |
| invoices-with-errors/invoice-003 | 15/15 | line items add up to the subtotal (expected) | $0.00280 | 5.4s |
| invoices-with-errors/invoice-004 | 51/51 | quantity x unit price = amount (expected) | $0.01217 | 15.7s |
| invoices-with-errors/invoice-005 | 19/19 | quantity x unit price = amount (expected) | $0.00316 | 6.8s |
| invoices-with-errors/invoice-006 | 27/27 | subtotal - discount + tax = total (expected) | $0.00510 | 16.4s |
| invoices-with-errors/invoice-007 | 27/27 | quantity x unit price = amount (expected) | $0.00575 | 8.1s |
| invoices-with-errors/invoice-008 | 55/55 | line items add up to the subtotal (expected) | $0.01156 | 17.1s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| invoices/invoice-002 | vendor_name | match | `"Kestrel Office Supply"` | `"KESTREL OFFICE SUPPLY"` | no |
| invoices/invoice-006 | vendor_name | match | `"Bluegate Logistics Ltd"` | `"BLUEGATE LOGISTICS LTD"` | no |
| invoices/invoice-010 | vendor_name | match | `"Saffron Print House"` | `"SAFFRON PRINT HOUSE"` | no |
| invoices-with-errors/invoice-002 | vendor_name | match | `"Saffron Print House"` | `"SAFFRON PRINT HOUSE"` | no |
| invoices-with-errors/invoice-006 | vendor_name | match | `"Northgate Design Studio"` | `"NORTHGATE DESIGN STUDIO"` | no |
