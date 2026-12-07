# E-commerce Launch Analytics: SQL Warehouse, Data-Quality Tests & KPI Dashboard

> **Built on my company's real data; published with synthetic data for confidentiality.**
> The code, SQL, tests and dashboard are the same ones I use on the real exports. Only the numbers in this repo are generated.

I co-founded a family-owned knitwear brand and launched our online store. To understand the launch, I built a small analytics pipeline. It loads Shopify order and session exports and Meta Ads data into a layered SQL warehouse, tests the data for quality problems, and produces a KPI dashboard.

![Dashboard preview](reports/dashboard_preview.png)

## What it does

| Step | File | What happens |
|---|---|---|
| 1. Generate | `src/generate_data.py` | Creates a synthetic dataset with the **same columns** as real Shopify and Meta exports, including deliberately injected data problems |
| 2. Load & transform | `src/build_warehouse.py`, `sql/` | Loads CSVs into SQLite in three layers: **raw → core → semantic** |
| 3. Validate | `tests/validate_warehouse.py` | Runs data-quality tests (duplicates, nulls, reconciliation, referential integrity) and writes `reports/data_quality_report.md` |
| 4. Report | `src/dashboard.py` | Reads only the semantic SQL views and builds `reports/dashboard.html` |

## Warehouse layers

- **Raw:** exactly what the exports contained, with no changes.
- **Core** (`sql/01_core.sql`): de-duplicated on `order_id`, null keys handled, totals **recomputed from their parts** instead of trusted from the export, and types and dates standardized.
- **Semantic** (`sql/02_semantic.sql`, `sql/03_advanced_kpis.sql`): business-ready views such as `kpi_summary`, `kpi_advanced`, `daily_kpis`, `funnel`, `source_performance`, `cohort_retention`, `inventory_sell_through`, `monthly_kpis` and `ad_creative_performance`.

## Data-quality tests

The raw layer intentionally contains duplicate rows, a missing `customer_id`, and an order whose total doesn't add up. The tests **detect** these in raw and **assert** that core is clean and still reconciles to the source:

- Primary key uniqueness
- No null keys
- Source-to-target row counts
- Gross sales reconcile to raw after de-duplication
- Order header totals equal the sum of their line items
- Shipped dates never before order dates, refunds never above net sales, every product has a unit cost
- Referential integrity (every line item has a parent order)
- No negative amounts
- Funnel monotonicity (cart ≥ checkout ≥ completed)
- Ad clicks ≤ impressions

See [`reports/data_quality_report.md`](reports/data_quality_report.md).

## KPIs tracked

Full formulas are in [`docs/KPI_DEFINITIONS.md`](docs/KPI_DEFINITIONS.md).

- **Sales:** gross, net and total sales, AOV, units per transaction, discount rate, sales by channel and product
- **Conversion:** conversion rate, revenue per session, funnel, cart abandonment, checkout completion, by source and device
- **Acquisition:** platform ROAS, MER (blended ROAS), CPM, CTR, CPC, cost per purchase, blended CAC, paid revenue share
- **Profitability:** gross margin, break-even ROAS, contribution margin per order, monthly contribution vs. ad spend
- **Customers:** returning customer rate, orders per customer, 90-day CLV, CLV:CAC, cohort retention, days between orders
- **Operations:** fulfillment rate, days to ship, return rate, inventory sell-through
- **Data quality:** % records passing checks, duplicate rate, reconciliation variance, freshness

## Key findings (pattern from the real launch, shown here with synthetic numbers)

- Paid Meta ads brought the most traffic but converted at a lower rate than organic and direct traffic, so I judged ads on margin (ROAS vs. break-even ROAS) rather than on clicks.
- The largest funnel drop is between landing and add-to-cart, so product pages are the next thing to test.
- Launch week and in-person pop-up events drove a large share of early sales.

## Run it

```bash
pip install -r requirements.txt
python run_all.py          # generate → build warehouse → validate → dashboard
open reports/dashboard.html
```

## Tools

Python (pandas, NumPy, Matplotlib) · SQL (SQLite, window functions, views) · data modeling · data validation
