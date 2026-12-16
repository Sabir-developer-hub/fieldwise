# fieldwise eval: gemini-3.5-flash-lite, 8 documents

| Metric | Result |
|---|---|
| Documents | 8 (10 pages) |
| Fields correct | **80.3%** (183/228) |
| Fields exactly as in the key | 79.0% |
| Fields the document has, found correctly | 79.5% |
| Documents fully correct | 0/8 |
| Documents with a false rule alarm | 0 |
| Wrong fields sent to review | 39/45 |
| Review queue | 43 fields, 4 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 0 |
| Cost | $0.0407 total, $0.0051 per document, $0.0041 per page |
| Latency | 10.75s mean, 22.12s p95 |
| Model calls | 9 |

Outcomes: exact 171, match 3, empty 9, wrong 45, missed 0, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **0.92**

| Confidence | Fields | Correct |
|---|---|---|
| 0.0-0.5 | 1 | 1 (100%) |
| 0.5-0.7 | 42 | 3 (7%) |
| 0.9-1.0 | 9 | 9 (100%) |
| 1.0 | 176 | 170 (97%) |

Review queue at each threshold (45 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 1 of 228 | 0 of 45 |
| 0.7 | 43 of 228 | 39 of 45 |
| 0.8 | 43 of 228 | 39 of 45 |
| 0.95 | 52 of 228 | 39 of 45 |
| 1.0 | 52 of 228 | 39 of 45 |

## By field

| Field | Correct | Exact |
|---|---|---|
| currency | 8/8 | 8/8 |
| customer_name | 3/8 | 3/8 |
| discount | 8/8 | 8/8 |
| due_date | 8/8 | 8/8 |
| invoice_date | 8/8 | 8/8 |
| invoice_number | 7/8 | 7/8 |
| line_items[].amount | 35/35 | 35/35 |
| line_items[].description | 8/35 | 5/35 |
| line_items[].quantity | 35/35 | 35/35 |
| line_items[].unit_price | 35/35 | 35/35 |
| subtotal | 8/8 | 8/8 |
| tax | 8/8 | 8/8 |
| total | 8/8 | 8/8 |
| vendor_address | 0/8 | 0/8 |
| vendor_name | 4/8 | 4/8 |

## By document

| Document | Correct | Rules failed | Cost | Time |
|---|---|---|---|---|
| scans-heldout/invoice-001 | 19/23 | — | $0.00325 | 7.1s |
| scans-heldout/invoice-002 | 16/19 | — | $0.00285 | 3.6s |
| scans-heldout/invoice-003 | 18/23 | — | $0.00338 | 6.0s |
| scans-heldout/invoice-004 | 34/43 | — | $0.00762 | 6.4s |
| scans-heldout/invoice-005 | 24/27 | — | $0.00818 | 22.1s |
| scans-heldout/invoice-006 | 12/15 | — | $0.00210 | 13.9s |
| scans-heldout/invoice-007 | 19/23 | — | $0.00333 | 11.9s |
| scans-heldout/invoice-008 | 41/55 | — | $0.00997 | 15.0s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| scans-heldout/invoice-001 | vendor_address | wrong | `"88 Wharf Street, Portland, OR 97209, USA"` | `"88WharfStreet, Portland,OR97209, USA"` | yes |
| scans-heldout/invoice-001 | customer_name | wrong | `"Orchid Bay Hotel"` | `"OrchidBayHotel"` | yes |
| scans-heldout/invoice-001 | line_items[0].description | wrong | `"Dessert platter"` | `"Dessertplatter"` | no |
| scans-heldout/invoice-001 | line_items[1].description | wrong | `"Lunch buffet, per guest"` | `"Lunchbuffet,perguest"` | yes |
| scans-heldout/invoice-002 | vendor_name | wrong | `"Quartzline Software Inc."` | `"QUARTZLINESOFTWAREINC."` | yes |
| scans-heldout/invoice-002 | vendor_address | wrong | `"2200 Cedar Avenue, Suite 400, Austin, TX 78701, USA"` | `"2200CedarAvenue,Suite400, Austin,TX78701, USA"` | yes |
| scans-heldout/invoice-002 | customer_name | wrong | `"Aurora Mobile Ltd"` | `"AuroraMobileLtd"` | yes |
| scans-heldout/invoice-002 | line_items[0].description | match | `"API platform subscription, monthly"` | `"API platform subscription,monthly"` | yes |
| scans-heldout/invoice-003 | vendor_address | wrong | `"Industriestrasse 18, 70565 Stuttgart, Germany"` | `"Industriestrasse 18, 70565Stuttgart, Germany"` | yes |
| scans-heldout/invoice-003 | customer_name | wrong | `"Ironbridge Robotics"` | `"lronbridge Robotics"` | no |
| scans-heldout/invoice-003 | line_items[0].description | wrong | `"Calibration service"` | `"Calibrationservice"` | no |
| scans-heldout/invoice-003 | line_items[1].description | wrong | `"Pipette set, adjustable"` | `"Pipetteset,adjustable"` | yes |
| scans-heldout/invoice-003 | line_items[2].description | wrong | `"Nitrile gloves, box of 100"` | `"Nitrilegloves,boxof100"` | yes |
| scans-heldout/invoice-004 | invoice_number | wrong | `"TI/2026/621"` | `"T1/2026/621"` | no |
| scans-heldout/invoice-004 | vendor_address | wrong | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot 14,1-9/2,Islamabad44000,Pakistan"` | yes |
| scans-heldout/invoice-004 | line_items[0].description | wrong | `"Banner, vinyl, lot 1"` | `"Banner,vinyl,lot"` | yes |
| scans-heldout/invoice-004 | line_items[1].description | wrong | `"Business cards, 500 pcs, lot 2"` | `"Businesscards,500pcs,lot2"` | yes |
| scans-heldout/invoice-004 | line_items[2].description | wrong | `"Brochure, tri-fold, 1000 pcs, lot 3"` | `"Brochure,tri-fold,1000pcs,lot3"` | yes |
| scans-heldout/invoice-004 | line_items[3].description | wrong | `"Business cards, 500 pcs, lot 4"` | `"Businesscards,500pcs,lot4"` | yes |
| scans-heldout/invoice-004 | line_items[4].description | wrong | `"Business cards, 500 pcs, lot 5"` | `"Business cards,500pcs,lot"` | yes |
| scans-heldout/invoice-004 | line_items[6].description | wrong | `"Business cards, 500 pcs, lot 7"` | `"Business cards,500pcs,lot7"` | yes |
| scans-heldout/invoice-004 | line_items[7].description | wrong | `"Brochure, tri-fold, 1000 pcs, lot 8"` | `"Brochure,tri-fold,1000pcs,lot8"` | yes |
| scans-heldout/invoice-005 | vendor_address | wrong | `"Industriestrasse 18, 70565 Stuttgart, Germany"` | `"Industriestrasse 18, 70565Stuttgart, Germany"` | yes |
| scans-heldout/invoice-005 | line_items[0].description | match | `"Pipette set, adjustable"` | `"Pipette set,adjustable"` | yes |
| scans-heldout/invoice-005 | line_items[1].description | wrong | `"Centrifuge tubes, case of 500"` | `"Centrifuge tubes,case of500"` | yes |
| scans-heldout/invoice-005 | line_items[2].description | wrong | `"Nitrile gloves, box of 100"` | `"Nitrile gloves,boxof100"` | yes |
| scans-heldout/invoice-006 | vendor_name | wrong | `"Kestrel Office Supply"` | `"KESTRELOFFICESUPPLY"` | yes |
| scans-heldout/invoice-006 | vendor_address | wrong | `"41 Larkspur Road, Leeds LS2 7HD, United Kingdom"` | `"41LarkspurRoad, LeedsLS27HD, UnitedKingdom"` | yes |
| scans-heldout/invoice-006 | customer_name | wrong | `"Tamarind Health Clinic"` | `"TamarindHealth Clinic"` | yes |
| scans-heldout/invoice-006 | line_items[0].description | match | `"Toner cartridge, black"` | `"Toner cartridge,black"` | yes |
| scans-heldout/invoice-007 | vendor_name | wrong | `"Quartzline Software Inc."` | `"Quartzline SoftwareInc."` | yes |
| scans-heldout/invoice-007 | vendor_address | wrong | `"2200 Cedar Avenue, Suite 400, Austin, TX 78701, USA"` | `"2200 CedarAvenue,Suite400, Austin,TX78701, USA"` | yes |
| scans-heldout/invoice-007 | line_items[1].description | wrong | `"Support hours"` | `"Supporthours"` | no |
| scans-heldout/invoice-007 | line_items[2].description | wrong | `"Onboarding workshop"` | `"Onboardingworkshop"` | no |
| scans-heldout/invoice-008 | vendor_name | wrong | `"Saffron Print House"` | `"SaffronPrint House"` | yes |
| scans-heldout/invoice-008 | vendor_address | wrong | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot14,1-9/2,Islamabad44000,Pakistan"` | yes |
| scans-heldout/invoice-008 | customer_name | wrong | `"Tamarind Health Clinic"` | `"TamarindHealth Clinic"` | yes |
| scans-heldout/invoice-008 | line_items[0].description | wrong | `"Brochure, tri-fold, 1000 pcs, lot 1"` | `"Brochure,tri-fold,1000pcs,lot1"` | yes |
| scans-heldout/invoice-008 | line_items[1].description | wrong | `"A1 poster print, lot 2"` | `"A1posterprint,lot2"` | yes |
| scans-heldout/invoice-008 | line_items[2].description | wrong | `"Business cards, 500 pcs, lot 3"` | `"Businesscards,500pcs,lot3"` | yes |
| scans-heldout/invoice-008 | line_items[3].description | wrong | `"A1 poster print, lot 4"` | `"A1posterprint,lot4"` | yes |
| scans-heldout/invoice-008 | line_items[4].description | wrong | `"Business cards, 500 pcs, lot 5"` | `"Business cards,500pcs,lot5"` | yes |
| scans-heldout/invoice-008 | line_items[5].description | wrong | `"Design proof revision, lot 6"` | `"Design proof revision,lot6"` | yes |
| scans-heldout/invoice-008 | line_items[6].description | wrong | `"Business cards, 500 pcs, lot 7"` | `"Business cards,500pcs,lot7"` | yes |
| scans-heldout/invoice-008 | line_items[7].description | wrong | `"Banner, vinyl, lot 8"` | `"Banner,viny,o"` | yes |
| scans-heldout/invoice-008 | line_items[8].description | wrong | `"Brochure, tri-fold, 1000 pcs, lot 9"` | `"Brochure,tri-fold,1000pcs,lot9"` | yes |
| scans-heldout/invoice-008 | line_items[9].description | wrong | `"Brochure, tri-fold, 1000 pcs, lot 10"` | `"Brochure,tri-fold,1000pcs,lot10"` | yes |
| scans-heldout/invoice-008 | line_items[10].description | wrong | `"Banner, vinyl, lot 11"` | `"Banner,vinyl,ot11"` | yes |
