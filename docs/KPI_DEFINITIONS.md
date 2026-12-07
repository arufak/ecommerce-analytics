# KPI Definitions

Every KPI is computed in SQL (`sql/02_semantic.sql`, `sql/03_advanced_kpis.sql`). Taxes are treated as pass-through and excluded from profitability.

## Sales & traffic
| KPI | Definition |
|---|---|
| Gross sales | Sum of line-item prices before discounts |
| Net sales | Gross sales − discounts |
| Total sales | Net sales + shipping charged + taxes |
| Average order value (AOV) | Total sales ÷ orders |
| Conversion rate | Sessions that completed checkout ÷ sessions |
| Returning customer rate | Orders from customers with a previous order ÷ orders |
| Fulfillment rate | Fulfilled orders ÷ orders |

## Conversion
| KPI | Definition |
|---|---|
| Revenue per session | Total sales ÷ sessions |
| Cart abandonment rate | 1 − (completed checkouts ÷ sessions that added to cart) |
| Checkout completion rate | Completed checkouts ÷ sessions that reached checkout |

## Acquisition
| KPI | Definition |
|---|---|
| ROAS (platform) | Purchase value attributed by Meta ÷ Meta ad spend |
| MER (blended ROAS) | Total sales from all channels ÷ ad spend |
| CPM | Ad spend ÷ impressions × 1,000 |
| CTR | Link clicks ÷ impressions |
| CPC | Ad spend ÷ link clicks |
| Cost per purchase | Ad spend ÷ attributed purchases |
| Blended CAC | Ad spend ÷ new customers (all channels) |
| Paid revenue share | Revenue from paid-ad sessions ÷ total sales |

## Order economics & profitability
| KPI | Definition |
|---|---|
| Units per transaction | Units sold ÷ orders |
| Discount rate | Discounts ÷ gross sales |
| Gross margin | (Net sales − product cost) ÷ net sales |
| Break-even ROAS | 1 ÷ gross margin. The ROAS ads must beat to cover product cost |
| Contribution margin per order | (Net sales − refunds − product cost + shipping charged − shipping label cost − payment fees − ad spend) ÷ orders |

## Customers
| KPI | Definition |
|---|---|
| Orders per customer | Orders ÷ unique customers (90-day window) |
| CLV (90-day) | Net AOV after refunds × orders per customer × gross margin |
| CLV : CAC | CLV ÷ blended CAC. About 3:1 is a common rule-of-thumb target |
| Cohort retention | % of customers acquired in a month who order again in later months |
| Days between orders | Average gap between a customer's consecutive orders |

## Operations
| KPI | Definition |
|---|---|
| Return rate | Returned online orders ÷ online orders |
| Days to ship | Ship date − order date |
| Inventory sell-through | Units sold ÷ units received |

## Data quality (`reports/data_quality_report.md`)
| KPI | Definition |
|---|---|
| Records passing all checks | Raw order rows with no duplicate, null key, or total mismatch ÷ raw order rows |
| Duplicate rate | (Rows − distinct order IDs) ÷ rows |
| Reconciliation variance | Exported total sales − total recomputed from components |
| Freshness | Timestamp of the latest source record and of the warehouse load |
