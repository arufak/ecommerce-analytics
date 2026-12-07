# Data Quality Report

| Layer | Test | Result | Status |
|---|---|---|---|
| raw | Duplicate order_id rows | 2 | found, handled in core |
| raw | Orders missing customer_id | 1 | found, handled in core |
| raw | Orders where total != gross - discounts + shipping + taxes | 1 | found, handled in core |
| core | Primary key unique (order_id) | 0 | PASS |
| core | No NULL customer_id | 0 | PASS |
| core | Row count = distinct orders in raw (source-to-target) | 0 | PASS |
| core | Gross sales reconcile to raw (de-duplicated) | 0 | PASS |
| core | Order header gross = sum of its line items | 0 | PASS |
| core | Every order line has a parent order (referential integrity) | 0 | PASS |
| core | No negative amounts | 0 | PASS |
| core | Funnel is monotonic (cart >= checkout >= completed) | 0 | PASS |
| core | Shipped date is never before order date | 0 | PASS |
| core | Refund never exceeds net sales | 0 | PASS |
| core | Every product has a unit cost (needed for margin KPIs) | 0 | PASS |
| core | Ad clicks never exceed impressions | 0 | PASS |

## Data-quality KPIs

| KPI | Value |
|---|---|
| Raw order records passing all checks | 98.2% |
| Duplicate rate (raw orders) | 0.9% |
| Reconciliation variance: reported vs. recomputed total sales | $10.00 |
| Latest source record (freshness) | 2026-05-29 22:57:00 |
| Warehouse loaded at (UTC) | 2026-12-07 18:35:46 |

**12 of 12 core tests passed.**
