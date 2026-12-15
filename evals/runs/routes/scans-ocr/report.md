# fieldwise eval: gemini-3.1-flash-lite, 12 documents

| Metric | Result |
|---|---|
| Documents | 12 (15 pages) |
| Fields correct | **78.6%** (280/356) |
| Fields exactly as in the key | 77.5% |
| Fields the document has, found correctly | 77.5% |
| Documents fully correct | 0/12 |
| Documents with a false rule alarm | 0 |
| Wrong fields sent to review | 67/76 |
| Review queue | 75 fields, 8 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 0 |
| Cost | $0.0355 total, $0.0030 per document, $0.0024 per page |
| Latency | 5.14s mean, 11.59s p95 |
| Model calls | 14 |

Outcomes: exact 258, match 4, empty 18, wrong 76, missed 0, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **0.91**

| Confidence | Fields | Correct |
|---|---|---|
| 0.0-0.5 | 5 | 5 (100%) |
| 0.5-0.7 | 70 | 3 (4%) |
| 0.9-1.0 | 18 | 18 (100%) |
| 1.0 | 263 | 254 (97%) |

Review queue at each threshold (76 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 5 of 356 | 0 of 76 |
| 0.7 | 75 of 356 | 67 of 76 |
| 0.8 | 75 of 356 | 67 of 76 |
| 0.95 | 93 of 356 | 67 of 76 |
| 1.0 | 93 of 356 | 67 of 76 |

## By field

| Field | Correct | Exact |
|---|---|---|
| currency | 12/12 | 12/12 |
| customer_name | 3/12 | 3/12 |
| discount | 12/12 | 12/12 |
| due_date | 12/12 | 12/12 |
| invoice_date | 12/12 | 12/12 |
| invoice_number | 10/12 | 9/12 |
| line_items[].amount | 56/56 | 56/56 |
| line_items[].description | 8/56 | 6/56 |
| line_items[].quantity | 56/56 | 56/56 |
| line_items[].unit_price | 56/56 | 56/56 |
| subtotal | 12/12 | 12/12 |
| tax | 12/12 | 12/12 |
| total | 12/12 | 12/12 |
| vendor_address | 0/12 | 0/12 |
| vendor_name | 7/12 | 6/12 |

## By document

| Document | Correct | Rules failed | Cost | Time |
|---|---|---|---|---|
| scans/invoice-001 | 19/23 | — | $0.00170 | 3.4s |
| scans/invoice-002 | 17/23 | — | $0.00203 | 3.5s |
| scans/invoice-003 | 16/19 | — | $0.00159 | 3.0s |
| scans/invoice-004 | 35/47 | — | $0.00338 | 6.5s |
| scans/invoice-005 | 17/19 | — | $0.00140 | 3.0s |
| scans/invoice-006 | 19/23 | — | $0.00185 | 3.3s |
| scans/invoice-007 | 20/27 | — | $0.00212 | 4.7s |
| scans/invoice-008 | 39/51 | — | $0.00475 | 9.2s |
| scans/invoice-009 | 20/23 | — | $0.00202 | 4.0s |
| scans/invoice-010 | 19/23 | — | $0.00382 | 6.7s |
| scans/invoice-011 | 14/19 | — | $0.00155 | 2.7s |
| scans/invoice-012 | 45/59 | — | $0.00925 | 11.6s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| scans/invoice-001 | vendor_name | match | `"Meridian Lab Equipment"` | `"Meridian Lab.Equipment"` | yes |
| scans/invoice-001 | vendor_address | wrong | `"Industriestrasse 18, 70565 Stuttgart, Germany"` | `"Industriestrasse 18, 70565Stuttgart, Germany"` | yes |
| scans/invoice-001 | customer_name | wrong | `"Orchid Bay Hotel"` | `"OrchidBayHotel"` | yes |
| scans/invoice-001 | line_items[0].description | wrong | `"Benchtop pH meter"` | `"BenchtoppHmeter"` | yes |
| scans/invoice-001 | line_items[1].description | wrong | `"Nitrile gloves, box of 100"` | `"Nitrile gloves,box of100"` | yes |
| scans/invoice-002 | vendor_name | wrong | `"Kestrel Office Supply"` | `"KESTRELOFFICESUPPLY"` | yes |
| scans/invoice-002 | vendor_address | wrong | `"41 Larkspur Road, Leeds LS2 7HD, United Kingdom"` | `"41LarkspurRoad, LeedsLS27HD, UnitedKingdom"` | yes |
| scans/invoice-002 | customer_name | wrong | `"Pinecrest Property Management"` | `"PinecrestProperty Management"` | yes |
| scans/invoice-002 | line_items[0].description | wrong | `"Ergonomic office chair"` | `"Ergonomicoffice chair"` | no |
| scans/invoice-002 | line_items[1].description | wrong | `"Desk lamp, LED"` | `"Desklamp,LED"` | yes |
| scans/invoice-002 | line_items[2].description | wrong | `"Whiteboard markers, pack of 12"` | `"Whiteboardmarkers,packof12"` | yes |
| scans/invoice-003 | vendor_address | wrong | `"41 Larkspur Road, Leeds LS2 7HD, United Kingdom"` | `"41LarkspurRoad, LeedsLS27HD, UnitedKingdom"` | yes |
| scans/invoice-003 | customer_name | wrong | `"Ravenwood Analytics"` | `"RavenwoodAnalytics"` | yes |
| scans/invoice-003 | line_items[0].description | wrong | `"A4 copy paper, 5-ream box"` | `"A4copy paper,5-reambox"` | yes |
| scans/invoice-003 | line_items[1].description | match | `"Toner cartridge, black"` | `"Toner cartridge,black"` | yes |
| scans/invoice-004 | invoice_number | wrong | `"TI/2026/563"` | `"Tl/2026/563"` | no |
| scans/invoice-004 | vendor_address | wrong | `"Keizersgracht 210, 1016 DZ Amsterdam, Netherlands"` | `"Keizersgracht210, 1016DZAmsterdam, Netherlands"` | yes |
| scans/invoice-004 | customer_name | wrong | `"Tamarind Health Clinic"` | `"TamarindHealthClinic"` | yes |
| scans/invoice-004 | line_items[0].description | wrong | `"Logo design, lot 1"` | `"Logo design,lot1"` | yes |
| scans/invoice-004 | line_items[1].description | wrong | `"Design hours, lot 2"` | `"Design hours,lot2"` | yes |
| scans/invoice-004 | line_items[2].description | wrong | `"Website mockups, per page, lot 3"` | `"Websitemockups,perpage,o"` | yes |
| scans/invoice-004 | line_items[3].description | wrong | `"Brand guidelines document, lot 4"` | `"Brandguidelinesdocument,lot4"` | yes |
| scans/invoice-004 | line_items[4].description | wrong | `"Website mockups, per page, lot 5"` | `"Websitemockups,perpage,lot5"` | yes |
| scans/invoice-004 | line_items[5].description | wrong | `"Stock image licence, lot 6"` | `"Stock image licence,lot6"` | yes |
| scans/invoice-004 | line_items[6].description | wrong | `"Stock image licence, lot 7"` | `"Stockimage licence,lot7"` | yes |
| scans/invoice-004 | line_items[7].description | wrong | `"Stock image licence, lot 8"` | `"Stock image licence,lot8"` | yes |
| scans/invoice-004 | line_items[8].description | wrong | `"Stock image licence, lot 9"` | `"Stock image licence,lot9"` | yes |
| scans/invoice-005 | vendor_address | wrong | `"Keizersgracht 210, 1016 DZ Amsterdam, Netherlands"` | `"Keizersgracht210, 1016DZAmsterdam, Netherlands"` | yes |
| scans/invoice-005 | customer_name | wrong | `"Pinecrest Property Management"` | `"PinecrestPropertyManagement"` | yes |
| scans/invoice-006 | vendor_name | wrong | `"Bluegate Logistics Ltd"` | `"BLUEGATELOGISTICS LTD"` | yes |
| scans/invoice-006 | vendor_address | wrong | `"Unit 9, Harbour Park, Felixstowe IP11 3QR, United Kingdom"` | `"Unit9,HarbourPark, FelixstoweIP113QR, UnitedKingdom"` | yes |
| scans/invoice-006 | customer_name | wrong | `"Tamarind Health Clinic"` | `"TamarindHealth Clinic"` | yes |
| scans/invoice-006 | line_items[2].description | wrong | `"Pallet storage, per week"` | `"Palletstorage,perweek"` | yes |
| scans/invoice-007 | vendor_name | wrong | `"Saffron Print House"` | `"Saffron PrintHouse"` | yes |
| scans/invoice-007 | vendor_address | wrong | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot14,1-9/2, Islamabad44000, Pakistan"` | yes |
| scans/invoice-007 | customer_name | wrong | `"Ironbridge Robotics"` | `"lronbridge Robotics"` | no |
| scans/invoice-007 | line_items[0].description | wrong | `"Business cards, 500 pcs"` | `"Business cards,500pcs"` | yes |
| scans/invoice-007 | line_items[1].description | wrong | `"A1 poster print"` | `"A1posterprint"` | yes |
| scans/invoice-007 | line_items[2].description | wrong | `"Brochure, tri-fold, 1000 pcs"` | `"Brochure,tri-fold,1000pcs"` | yes |
| scans/invoice-007 | line_items[3].description | wrong | `"Design proof revision"` | `"Design proofrevision"` | no |
| scans/invoice-008 | invoice_number | match | `"TI/2026/212"` | `"Ti/2026/212"` | no |
| scans/invoice-008 | vendor_address | wrong | `"88 Wharf Street, Portland, OR 97209, USA"` | `"88WharStt,Porand,R97209,A"` | yes |
| scans/invoice-008 | customer_name | wrong | `"Aurora Mobile Ltd"` | `"Aurora MobileLtd"` | yes |
| scans/invoice-008 | line_items[0].description | wrong | `"Dessert platter, lot 1"` | `"Dessertplatter,lot1"` | yes |
| scans/invoice-008 | line_items[1].description | wrong | `"Dessert platter, lot 2"` | `"Dessertplatter,lot2"` | yes |
| scans/invoice-008 | line_items[2].description | wrong | `"Equipment rental, lot 3"` | `"Equipmentrentalot"` | no |
| scans/invoice-008 | line_items[3].description | wrong | `"Lunch buffet, per guest, lot 4"` | `"Lunchbuffet,perguest,lot4"` | yes |
| scans/invoice-008 | line_items[4].description | wrong | `"Staffing, per hour, lot 5"` | `"Staffing,perhour,lot5"` | yes |
| scans/invoice-008 | line_items[5].description | wrong | `"Dessert platter, lot 6"` | `"Dessertplatter,o"` | yes |
| scans/invoice-008 | line_items[6].description | wrong | `"Equipment rental, lot 7"` | `"Equipmentrental,lot7"` | yes |
| scans/invoice-008 | line_items[7].description | wrong | `"Coffee service, per hour, lot 8"` | `"Coffee service,perhour,lot8"` | yes |
| scans/invoice-008 | line_items[8].description | wrong | `"Equipment rental, lot 9"` | `"Equipmentrental,lot9"` | yes |
| scans/invoice-008 | line_items[9].description | wrong | `"Staffing, per hour, lot 10"` | `"Staffing,perhour,lot0"` | yes |
| scans/invoice-009 | vendor_address | wrong | `"Keizersgracht 210, 1016 DZ Amsterdam, Netherlands"` | `"Keizersgracht210, 1016DZAmsterdam, Netherlands"` | yes |
| scans/invoice-009 | line_items[0].description | wrong | `"Brand guidelines document"` | `"Brandguidelines document"` | no |
| scans/invoice-009 | line_items[1].description | wrong | `"Website mockups, per page"` | `"Websitemockups,perpage"` | yes |
| scans/invoice-010 | vendor_name | wrong | `"Saffron Print House"` | `"SAFFRONPRINTHOUSE"` | yes |
| scans/invoice-010 | vendor_address | wrong | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot14,1-9/2, Islamabad44000, Pakistan"` | yes |
| scans/invoice-010 | line_items[0].description | match | `"Brochure, tri-fold, 1000 pcs"` | `"Brochure,tri-fold,1000 pcs"` | yes |
| scans/invoice-010 | line_items[1].description | wrong | `"A1 poster print"` | `"A1posterprint"` | yes |
| scans/invoice-010 | line_items[2].description | wrong | `"Business cards, 500 pcs"` | `"Business cards,500pcs"` | yes |
| scans/invoice-011 | vendor_name | wrong | `"Quartzline Software Inc."` | `"Quartzline SoftwareInc."` | yes |
| scans/invoice-011 | vendor_address | wrong | `"2200 Cedar Avenue, Suite 400, Austin, TX 78701, USA"` | `"2200 CedarAvenue,Suite400, Austin,TX78701, USA"` | yes |
| scans/invoice-011 | customer_name | wrong | `"Ironbridge Robotics"` | `"lronbridge Robotics"` | no |
| scans/invoice-011 | line_items[0].description | wrong | `"API platform subscription, monthly"` | `"APIplatform subscription,monthly"` | yes |
| scans/invoice-011 | line_items[1].description | wrong | `"Additional user seats"` | `"Additionaluser seats"` | no |
| scans/invoice-012 | invoice_number | wrong | `"TI/2026/573"` | `"Tl/2026/573"` | no |
| scans/invoice-012 | vendor_address | wrong | `"Industriestrasse 18, 70565 Stuttgart, Germany"` | `"Industriestrasse18,70565StuttgartGermany"` | yes |
| scans/invoice-012 | line_items[0].description | wrong | `"Nitrile gloves, box of 100, lot 1"` | `"Nitrilegloves,boxof100,lot1"` | yes |
| scans/invoice-012 | line_items[1].description | wrong | `"Calibration service, lot 2"` | `"Calibrationservice,lot2"` | yes |
| scans/invoice-012 | line_items[2].description | wrong | `"Nitrile gloves, box of 100, lot 3"` | `"Nitrilegloves,boxof100,lot3"` | yes |
| scans/invoice-012 | line_items[3].description | wrong | `"Benchtop pH meter, lot 4"` | `"BenchtoppHmeter,lot4"` | yes |
| scans/invoice-012 | line_items[4].description | wrong | `"Nitrile gloves, box of 100, lot 5"` | `"Nitrilegloves,boxof100,lot5"` | yes |
| scans/invoice-012 | line_items[5].description | wrong | `"Calibration service, lot 6"` | `"Calibrationservice,lot6"` | yes |
| scans/invoice-012 | line_items[6].description | wrong | `"Benchtop pH meter, lot 7"` | `"BenchtoppH meter,lot7"` | yes |
| scans/invoice-012 | line_items[7].description | wrong | `"Pipette set, adjustable, lot 8"` | `"Pipette set,adjustable,ot"` | yes |
| scans/invoice-012 | line_items[8].description | wrong | `"Nitrile gloves, box of 100, lot 9"` | `"Nitrile gloves,boxof100,lot9"` | yes |
| scans/invoice-012 | line_items[9].description | wrong | `"Calibration service, lot 10"` | `"Calibration service,lot10"` | yes |
| scans/invoice-012 | line_items[10].description | wrong | `"Nitrile gloves, box of 100, lot 11"` | `"Nitrilegloves,boxof100,lot11"` | yes |
| scans/invoice-012 | line_items[11].description | wrong | `"Benchtop pH meter, lot 12"` | `"BenchtoppHmeter,lot12"` | yes |
