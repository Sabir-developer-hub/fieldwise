# fieldwise eval: gemini-3.1-flash-lite, 12 documents

| Metric | Result |
|---|---|
| Documents | 12 (15 pages) |
| Fields correct | **79.5%** (283/356) |
| Fields exactly as in the key | 78.1% |
| Fields the document has, found correctly | 78.4% |
| Documents fully correct | 0/12 |
| Documents with a false rule alarm | 0 |
| Wrong fields sent to review | 60/73 |
| Review queue | 84 fields, 24 of them read correctly (a failed rule queues all its fields, even when the document is what is wrong) |
| Repairs accepted | 1 |
| Cost | $0.0515 total, $0.0043 per document, $0.0034 per page |
| Latency | 6.82s mean, 18.67s p95 |
| Model calls | 18 |

Outcomes: exact 260, match 5, empty 18, wrong 71, missed 2, invented 0

## Confidence

Separation of right from wrong fields (AUROC, 0.5 = chance, 1 = perfect): **0.85**

| Confidence | Fields | Correct |
|---|---|---|
| 0.0-0.5 | 27 | 22 (81%) |
| 0.5-0.7 | 57 | 2 (4%) |
| 0.9-1.0 | 20 | 18 (90%) |
| 1.0 | 252 | 241 (96%) |

Review queue at each threshold (73 wrong fields in all):

| Review fields below | Fields to review | Wrong fields caught |
|---|---|---|
| 0.5 | 27 of 356 | 5 of 73 |
| 0.7 | 84 of 356 | 60 of 73 |
| 0.8 | 84 of 356 | 60 of 73 |
| 0.95 | 104 of 356 | 62 of 73 |
| 1.0 | 104 of 356 | 62 of 73 |

## By field

| Field | Correct | Exact |
|---|---|---|
| currency | 12/12 | 12/12 |
| customer_name | 5/12 | 5/12 |
| discount | 12/12 | 12/12 |
| due_date | 11/12 | 11/12 |
| invoice_date | 12/12 | 12/12 |
| invoice_number | 10/12 | 9/12 |
| line_items[].amount | 56/56 | 56/56 |
| line_items[].description | 9/56 | 6/56 |
| line_items[].quantity | 55/56 | 55/56 |
| line_items[].unit_price | 56/56 | 56/56 |
| subtotal | 12/12 | 12/12 |
| tax | 12/12 | 12/12 |
| total | 12/12 | 12/12 |
| vendor_address | 0/12 | 0/12 |
| vendor_name | 9/12 | 8/12 |

## By document

| Document | Correct | Rules failed | Cost | Time |
|---|---|---|---|---|
| photos/invoice-001 | 18/23 | — | $0.00170 | 3.8s |
| photos/invoice-002 | 17/23 | — | $0.00419 | 11.0s |
| photos/invoice-003 | 15/19 | — | $0.00156 | 3.0s |
| photos/invoice-004 | 36/47 | — | $0.00730 | 9.3s |
| photos/invoice-005 | 16/19 | — | $0.00140 | 2.9s |
| photos/invoice-006 | 21/23 | — | $0.00158 | 3.1s |
| photos/invoice-007 | 24/27 | — | $0.00255 | 5.1s |
| photos/invoice-008 | 38/51 | — | $0.01025 | 12.3s |
| photos/invoice-009 | 20/23 | — | $0.00167 | 3.2s |
| photos/invoice-010 | 18/23 | — | $0.00382 | 5.2s |
| photos/invoice-011 | 15/19 | — | $0.00301 | 4.4s |
| photos/invoice-012 | 45/59 | — | $0.01249 | 18.7s |

## Everything not exactly right

| Document | Field | Outcome | Key | Extracted | In review |
|---|---|---|---|---|---|
| photos/invoice-001 | vendor_name | wrong | `"Meridian Lab Equipment"` | `"MeridianLabEquipment"` | yes |
| photos/invoice-001 | vendor_address | wrong | `"Industriestrasse 18, 70565 Stuttgart, Germany"` | `"Industriestrasse 18, 70565Stuttgart, Germany"` | yes |
| photos/invoice-001 | customer_name | wrong | `"Orchid Bay Hotel"` | `"OrchidBay Hotel"` | yes |
| photos/invoice-001 | line_items[0].description | wrong | `"Benchtop pH meter"` | `"BenchtoppHmeter"` | yes |
| photos/invoice-001 | line_items[1].description | wrong | `"Nitrile gloves, box of 100"` | `"Nitrile gloves,boxof100"` | yes |
| photos/invoice-002 | vendor_name | wrong | `"Kestrel Office Supply"` | `"KESTRELOFFICESUPPLY"` | yes |
| photos/invoice-002 | vendor_address | wrong | `"41 Larkspur Road, Leeds LS2 7HD, United Kingdom"` | `"41LarkspurRoad, LeedsLS27HD, UnitedKingdom"` | yes |
| photos/invoice-002 | customer_name | wrong | `"Pinecrest Property Management"` | `"PinecrestProperty Management"` | yes |
| photos/invoice-002 | line_items[0].description | wrong | `"Ergonomic office chair"` | `"Ergonomicoffice chair"` | no |
| photos/invoice-002 | line_items[1].description | wrong | `"Desk lamp, LED"` | `"Desklamp,LED"` | yes |
| photos/invoice-002 | line_items[2].description | wrong | `"Whiteboard markers, pack of 12"` | `"Whiteboardmarkers,packof12"` | yes |
| photos/invoice-003 | due_date | missed | `"2026-08-02"` | — | no |
| photos/invoice-003 | vendor_address | wrong | `"41 Larkspur Road, Leeds LS2 7HD, United Kingdom"` | `"41LarkspurRoad, LeedsLS27HD, United Kingdom"` | yes |
| photos/invoice-003 | customer_name | wrong | `"Ravenwood Analytics"` | `"RavenwoodAnalytics"` | yes |
| photos/invoice-003 | line_items[0].description | wrong | `"A4 copy paper, 5-ream box"` | `"A4 copypaper,5-reambox"` | no |
| photos/invoice-003 | line_items[1].description | match | `"Toner cartridge, black"` | `"Toner cartridge,black"` | yes |
| photos/invoice-004 | invoice_number | wrong | `"TI/2026/563"` | `"Tl/2026/563"` | no |
| photos/invoice-004 | vendor_address | wrong | `"Keizersgracht 210, 1016 DZ Amsterdam, Netherlands"` | `"Keizersgracht210, 1016DZAmsterdam, Netherlands"` | yes |
| photos/invoice-004 | line_items[0].description | wrong | `"Logo design, lot 1"` | `"Logo design,lot1"` | yes |
| photos/invoice-004 | line_items[1].description | wrong | `"Design hours, lot 2"` | `"Design hours,lot2"` | yes |
| photos/invoice-004 | line_items[2].description | wrong | `"Website mockups, per page, lot 3"` | `"Websitmockups,erpage"` | yes |
| photos/invoice-004 | line_items[3].description | wrong | `"Brand guidelines document, lot 4"` | `"Brand guidelines documentlot4"` | yes |
| photos/invoice-004 | line_items[4].description | wrong | `"Website mockups, per page, lot 5"` | `"Websitemockups,perpage,lot5"` | yes |
| photos/invoice-004 | line_items[5].description | wrong | `"Stock image licence, lot 6"` | `"Stockimage licence,lot6"` | yes |
| photos/invoice-004 | line_items[6].description | wrong | `"Stock image licence, lot 7"` | `"Stock image licence,lot7"` | yes |
| photos/invoice-004 | line_items[7].description | wrong | `"Stock image licence, lot 8"` | `"Stockimage licence,lot8"` | yes |
| photos/invoice-004 | line_items[8].description | wrong | `"Stock image licence, lot 9"` | `"Stock image licence,lot9"` | yes |
| photos/invoice-005 | vendor_address | wrong | `"Keizersgracht 210, 1016 DZ Amsterdam, Netherlands"` | `"Keizersgracht210, 1016DZAmsterdam, Netherlands"` | yes |
| photos/invoice-005 | customer_name | wrong | `"Pinecrest Property Management"` | `"PinecrestProperty Management"` | yes |
| photos/invoice-005 | line_items[1].description | wrong | `"Brand guidelines document"` | `"Brand guidelinesdocument"` | no |
| photos/invoice-006 | vendor_name | match | `"Bluegate Logistics Ltd"` | `"BLUEGATE LOGISTICS LTD"` | no |
| photos/invoice-006 | vendor_address | wrong | `"Unit 9, Harbour Park, Felixstowe IP11 3QR, United Kingdom"` | `"Unit9HarbourPark, FelixstoweP113QR, UnitedKingom"` | yes |
| photos/invoice-006 | line_items[2].description | wrong | `"Pallet storage, per week"` | `"Pallet storage,perweek"` | yes |
| photos/invoice-007 | vendor_address | wrong | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot14,1-9/2, Islamabad44000, Pakistan"` | yes |
| photos/invoice-007 | customer_name | wrong | `"Ironbridge Robotics"` | `"lronbridge Robotics"` | no |
| photos/invoice-007 | line_items[0].description | match | `"Business cards, 500 pcs"` | `"Business cards,500 pcs"` | no |
| photos/invoice-007 | line_items[1].description | wrong | `"A1 poster print"` | `"A1posterprint"` | yes |
| photos/invoice-007 | line_items[2].description | match | `"Brochure, tri-fold, 1000 pcs"` | `"Brochure,tri-fold,1000 pcs"` | yes |
| photos/invoice-008 | invoice_number | wrong | `"TI/2026/212"` | `"T/2026/212"` | no |
| photos/invoice-008 | vendor_address | wrong | `"88 Wharf Street, Portland, OR 97209, USA"` | `"88Whatand709A"` | yes |
| photos/invoice-008 | line_items[0].description | wrong | `"Dessert platter, lot 1"` | `"Dessert platter,lot1"` | yes |
| photos/invoice-008 | line_items[1].description | wrong | `"Dessert platter, lot 2"` | `"Dessertlatter,ot"` | yes |
| photos/invoice-008 | line_items[2].description | wrong | `"Equipment rental, lot 3"` | `"Equipmentrental,lot3"` | yes |
| photos/invoice-008 | line_items[3].description | wrong | `"Lunch buffet, per guest, lot 4"` | `"unchbuftgt"` | no |
| photos/invoice-008 | line_items[3].quantity | missed | `1.0` | — | no |
| photos/invoice-008 | line_items[4].description | wrong | `"Staffing, per hour, lot 5"` | `"Staffing,perhour,ot"` | yes |
| photos/invoice-008 | line_items[5].description | wrong | `"Dessert platter, lot 6"` | `"Dessertlattr"` | yes |
| photos/invoice-008 | line_items[6].description | wrong | `"Equipment rental, lot 7"` | `"Equipmentrental,lot7"` | yes |
| photos/invoice-008 | line_items[7].description | wrong | `"Coffee service, per hour, lot 8"` | `"Coffeesrvicerour,lo"` | yes |
| photos/invoice-008 | line_items[8].description | wrong | `"Equipment rental, lot 9"` | `"Equipmentrental,lot9"` | yes |
| photos/invoice-008 | line_items[9].description | wrong | `"Staffing, per hour, lot 10"` | `"Staffingeouro0"` | yes |
| photos/invoice-009 | vendor_address | wrong | `"Keizersgracht 210, 1016 DZ Amsterdam, Netherlands"` | `"Keizersgracht210, 1016DZAmsterdam, Netherlands"` | yes |
| photos/invoice-009 | line_items[0].description | wrong | `"Brand guidelines document"` | `"Brandguidelines document"` | no |
| photos/invoice-009 | line_items[1].description | wrong | `"Website mockups, per page"` | `"Websitemockups,perpage"` | yes |
| photos/invoice-010 | vendor_name | wrong | `"Saffron Print House"` | `"SAFFRONPRINTHOUSE"` | yes |
| photos/invoice-010 | vendor_address | wrong | `"Plot 14, I-9/2, Islamabad 44000, Pakistan"` | `"Plot14,1-9/2, Islamabad44000, Pakistan"` | yes |
| photos/invoice-010 | line_items[0].description | wrong | `"Brochure, tri-fold, 1000 pcs"` | `"Brochure,tri-fold,1000pcs"` | yes |
| photos/invoice-010 | line_items[1].description | wrong | `"A1 poster print"` | `"A1posterprint"` | yes |
| photos/invoice-010 | line_items[2].description | wrong | `"Business cards, 500 pcs"` | `"Business cards,500pcs"` | yes |
| photos/invoice-011 | vendor_address | wrong | `"2200 Cedar Avenue, Suite 400, Austin, TX 78701, USA"` | `"2200CedarAvenue,Suite400,Austin,TX78701,USA"` | yes |
| photos/invoice-011 | customer_name | wrong | `"Ironbridge Robotics"` | `"lronbridge Robotics"` | no |
| photos/invoice-011 | line_items[0].description | wrong | `"API platform subscription, monthly"` | `"APIplatform subscription,monthly"` | yes |
| photos/invoice-011 | line_items[1].description | wrong | `"Additional user seats"` | `"Additionaluser seats"` | no |
| photos/invoice-012 | invoice_number | match | `"TI/2026/573"` | `"Ti/2026/573"` | no |
| photos/invoice-012 | vendor_address | wrong | `"Industriestrasse 18, 70565 Stuttgart, Germany"` | `"Industriestrasse18,70565Stuttgart,Gemany"` | yes |
| photos/invoice-012 | customer_name | wrong | `"Ironbridge Robotics"` | `"lronbridge Robotics"` | no |
| photos/invoice-012 | line_items[0].description | wrong | `"Nitrile gloves, box of 100, lot 1"` | `"Nitrile gloves,boxof100,lot1"` | yes |
| photos/invoice-012 | line_items[1].description | wrong | `"Calibration service, lot 2"` | `"Calibration service,lot2"` | yes |
| photos/invoice-012 | line_items[2].description | wrong | `"Nitrile gloves, box of 100, lot 3"` | `"Nitrile gloves,boxof100,lot3"` | yes |
| photos/invoice-012 | line_items[3].description | wrong | `"Benchtop pH meter, lot 4"` | `"Benchtop pHmeter,lot4"` | yes |
| photos/invoice-012 | line_items[4].description | wrong | `"Nitrile gloves, box of 100, lot 5"` | `"Nitrilegloves,boxof100,lot5"` | yes |
| photos/invoice-012 | line_items[5].description | wrong | `"Calibration service, lot 6"` | `"Calibration service,lot6"` | yes |
| photos/invoice-012 | line_items[6].description | wrong | `"Benchtop pH meter, lot 7"` | `"Benchtop pH meter,lot7"` | yes |
| photos/invoice-012 | line_items[7].description | wrong | `"Pipette set, adjustable, lot 8"` | `"Pipette set,adjustable,ot"` | yes |
| photos/invoice-012 | line_items[8].description | wrong | `"Nitrile gloves, box of 100, lot 9"` | `"Nitrile gloves,boxof100,lot9"` | yes |
| photos/invoice-012 | line_items[9].description | wrong | `"Calibration service, lot 10"` | `"Calibration service,lot10"` | yes |
| photos/invoice-012 | line_items[10].description | wrong | `"Nitrile gloves, box of 100, lot 11"` | `"Nitrile gloves,boxof100,lot11"` | yes |
| photos/invoice-012 | line_items[11].description | wrong | `"Benchtop pH meter, lot 12"` | `"BenchtoppH meter,lot 12"` | yes |
