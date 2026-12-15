# fieldwise eval: gemini-3.1-flash-lite, 8 documents

| Metric | Result |
|---|---|
| Documents | 8 (10 pages) |
| Fields correct | **80.7%** (184/228) |
| Fields exactly as in the key | 80.3% |
| Fields the document has, found correctly | 79.9% |
| Documents fully correct | 0/8 |
| Documents with a false rule alarm | 0 |
| Wrong fields sent to review | 38/44 |
| Review queue | 63 fields, 25 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 2 |
| Cost | $0.0398 total, $0.0050 per document, $0.0040 per page |
| Latency | 18.41s mean, 65.67s p95 |
| Model calls | 14 |

Outcomes: exact 174, match 1, empty 9, wrong 43, missed 1, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **0.84**

| Confidence | Fields | Correct |
|---|---|---|
| 0.0-0.5 | 33 | 24 (73%) |
| 0.5-0.7 | 30 | 1 (3%) |
| 0.9-1.0 | 10 | 9 (90%) |
| 1.0 | 155 | 150 (97%) |

Review queue at each threshold (44 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 33 of 228 | 9 of 44 |
| 0.7 | 63 of 228 | 38 of 44 |
| 0.8 | 63 of 228 | 38 of 44 |
| 0.95 | 73 of 228 | 39 of 44 |
| 1.0 | 73 of 228 | 39 of 44 |

## By field

| Field | Correct | Exact |
|---|---|---|
| currency | 8/8 | 8/8 |
| customer_name | 6/8 | 6/8 |
| discount | 8/8 | 8/8 |
| due_date | 8/8 | 8/8 |
| invoice_date | 8/8 | 8/8 |
| invoice_number | 6/8 | 6/8 |
| line_items[].amount | 35/35 | 35/35 |
| line_items[].description | 8/35 | 7/35 |
| line_items[].quantity | 34/35 | 34/35 |
| line_items[].unit_price | 35/35 | 35/35 |
| subtotal | 8/8 | 8/8 |
| tax | 8/8 | 8/8 |
| total | 8/8 | 8/8 |
| vendor_address | 0/8 | 0/8 |
| vendor_name | 4/8 | 4/8 |

## By document

| Document | Correct | Rules failed | Cost | Time |
|---|---|---|---|---|
| photos-heldout/invoice-001 | 20/23 | — | $0.00197 | 3.7s |
| photos-heldout/invoice-002 | 15/19 | — | $0.00313 | 6.4s |
| photos-heldout/invoice-003 | 20/23 | — | $0.00437 | 30.3s |
| photos-heldout/invoice-004 | 33/43 | — | $0.00723 | 65.7s |
| photos-heldout/invoice-005 | 22/27 | — | $0.00498 | 10.1s |
| photos-heldout/invoice-006 | 12/15 | — | $0.00115 | 4.3s |
| photos-heldout/invoice-007 | 21/23 | — | $0.00388 | 9.5s |
| photos-heldout/invoice-008 | 41/55 | — | $0.01305 | 17.3s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| photos-heldout/invoice-001 | vendor_address | wrong | `"88 Wharf Street, Portland, OR 97209, USA"` | `"88WharfStreet, Portland,OR97209, USA"` | yes |
| photos-heldout/invoice-001 | line_items[1].description | wrong | `"Lunch buffet, per guest"` | `"Lunchbuffet,ergust"` | yes |
| photos-heldout/invoice-001 | line_items[2].description | wrong | `"Equipment rental"` | `"Equipmentrental"` | no |
| photos-heldout/invoice-002 | vendor_name | wrong | `"Quartzline Software Inc."` | `"QUARTZLINESOFTWAREINC."` | yes |
| photos-heldout/invoice-002 | vendor_address | wrong | `"2200 Cedar Avenue, Suite 400, Austin, TX 78701, USA"` | `"2200edarAvenueSuite400AustinTX78701, USA"` | yes |
| photos-heldout/invoice-002 | line_items[0].description | wrong | `"API platform subscription, monthly"` | `"APIplatformsubscription,monthly"` | yes |
| photos-heldout/invoice-002 | line_items[1].quantity | missed | `1.0` | — | no |
| photos-heldout/invoice-003 | vendor_address | wrong | `"Industriestrasse 18, 70565 Stuttgart, Germany"` | `"Industriestrasse 18, 70565Stuttgart, Germany"` | yes |
| photos-heldout/invoice-003 | customer_name | wrong | `"Ironbridge Robotics"` | `"lronbridge Robotics"` | no |
| photos-heldout/invoice-003 | line_items[1].description | match | `"Pipette set, adjustable"` | `"Pipette set,adjustable"` | yes |
| photos-heldout/invoice-003 | line_items[2].description | wrong | `"Nitrile gloves, box of 100"` | `"Nitrile gloves,boxof 100"` | yes |
| photos-heldout/invoice-004 | invoice_number | wrong | `"TI/2026/621"` | `"Tl/2026/621"` | no |
| photos-heldout/invoice-004 | vendor_address | wrong | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot14,1-9/2,Islamabad44000,Pakistan"` | yes |
| photos-heldout/invoice-004 | line_items[0].description | wrong | `"Banner, vinyl, lot 1"` | `"Banner,vinyl,ot"` | yes |
| photos-heldout/invoice-004 | line_items[1].description | wrong | `"Business cards, 500 pcs, lot 2"` | `"Businesscards,500pcs,lot2"` | yes |
| photos-heldout/invoice-004 | line_items[2].description | wrong | `"Brochure, tri-fold, 1000 pcs, lot 3"` | `"Brochure,tri-fold,000pcs,lo"` | yes |
| photos-heldout/invoice-004 | line_items[3].description | wrong | `"Business cards, 500 pcs, lot 4"` | `"Businesscards,500pcs,lot4"` | yes |
| photos-heldout/invoice-004 | line_items[4].description | wrong | `"Business cards, 500 pcs, lot 5"` | `"Businesscards,500pcs,lot5"` | yes |
| photos-heldout/invoice-004 | line_items[5].description | wrong | `"Design proof revision, lot 6"` | `"Designproofrevision,o"` | yes |
| photos-heldout/invoice-004 | line_items[6].description | wrong | `"Business cards, 500 pcs, lot 7"` | `"Businesscards,500pcs,lot7"` | yes |
| photos-heldout/invoice-004 | line_items[7].description | wrong | `"Brochure, tri-fold, 1000 pcs, lot 8"` | `"Brochure,tri-fold,1000pcs,lot8"` | yes |
| photos-heldout/invoice-005 | vendor_name | wrong | `"Meridian Lab Equipment"` | `"Meridian LabEquipment"` | yes |
| photos-heldout/invoice-005 | vendor_address | wrong | `"Industriestrasse 18, 70565 Stuttgart, Germany"` | `"Industriestrasse 18, 70565Stuttgart, Germany"` | yes |
| photos-heldout/invoice-005 | line_items[0].description | wrong | `"Pipette set, adjustable"` | `"Pipett etadjustab"` | yes |
| photos-heldout/invoice-005 | line_items[1].description | wrong | `"Centrifuge tubes, case of 500"` | `"Centrifuge tubes,caseof500"` | yes |
| photos-heldout/invoice-005 | line_items[2].description | wrong | `"Nitrile gloves, box of 100"` | `"Nitrilegloves,boxof100"` | yes |
| photos-heldout/invoice-006 | vendor_name | wrong | `"Kestrel Office Supply"` | `"KESTRELOFFICE SUPPLY"` | no |
| photos-heldout/invoice-006 | vendor_address | wrong | `"41 Larkspur Road, Leeds LS2 7HD, United Kingdom"` | `"41LarkspurRoad, LeedsLS27HD, UnitedKingdom"` | yes |
| photos-heldout/invoice-006 | line_items[0].description | wrong | `"Toner cartridge, black"` | `"Tonercartridge,black"` | yes |
| photos-heldout/invoice-007 | vendor_address | wrong | `"2200 Cedar Avenue, Suite 400, Austin, TX 78701, USA"` | `"2200CedarAvenue,Suite400,Austin,TX78701,USA"` | yes |
| photos-heldout/invoice-007 | customer_name | wrong | `"Ravenwood Analytics"` | `"RavenwoodAnalytics"` | yes |
| photos-heldout/invoice-008 | invoice_number | wrong | `"TI/2026/900"` | `"T1/2026/900"` | no |
| photos-heldout/invoice-008 | vendor_name | wrong | `"Saffron Print House"` | `"SaffronPrintHouse"` | yes |
| photos-heldout/invoice-008 | vendor_address | wrong | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot14,1-9/2,Islamabad44000.Pakistan"` | yes |
| photos-heldout/invoice-008 | line_items[0].description | wrong | `"Brochure, tri-fold, 1000 pcs, lot 1"` | `"Brochure,tri-fold,1000pcs,lot"` | yes |
| photos-heldout/invoice-008 | line_items[1].description | wrong | `"A1 poster print, lot 2"` | `"A1poster print,lot2"` | yes |
| photos-heldout/invoice-008 | line_items[2].description | wrong | `"Business cards, 500 pcs, lot 3"` | `"Businesscards,500pcs,ot"` | yes |
| photos-heldout/invoice-008 | line_items[3].description | wrong | `"A1 poster print, lot 4"` | `"A1posterprintlot4"` | yes |
| photos-heldout/invoice-008 | line_items[4].description | wrong | `"Business cards, 500 pcs, lot 5"` | `"Businesscards,500pcs,ot5"` | yes |
| photos-heldout/invoice-008 | line_items[5].description | wrong | `"Design proof revision, lot 6"` | `"Design proofrevision,lot6"` | yes |
| photos-heldout/invoice-008 | line_items[6].description | wrong | `"Business cards, 500 pcs, lot 7"` | `"Businesscards00pcs,"` | yes |
| photos-heldout/invoice-008 | line_items[7].description | wrong | `"Banner, vinyl, lot 8"` | `"Banner,viny,"` | yes |
| photos-heldout/invoice-008 | line_items[8].description | wrong | `"Brochure, tri-fold, 1000 pcs, lot 9"` | `"Brochure,tri-fold,1000pcs,lot9"` | yes |
| photos-heldout/invoice-008 | line_items[9].description | wrong | `"Brochure, tri-fold, 1000 pcs, lot 10"` | `"Brochure,tri-fold,1000pcs,lot10"` | yes |
| photos-heldout/invoice-008 | line_items[10].description | wrong | `"Banner, vinyl, lot 11"` | `"Bannrviny1"` | yes |
