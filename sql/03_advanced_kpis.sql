-- ADVANCED KPIs: efficiency, profitability, customers, operations.
-- Definitions are documented in docs/KPI_DEFINITIONS.md.

DROP VIEW IF EXISTS kpi_advanced;
CREATE VIEW kpi_advanced AS
WITH o AS (
    SELECT COUNT(*)                         AS orders,
           SUM(gross_sales)                 AS gross,
           SUM(discounts)                   AS discounts,
           SUM(net_sales)                   AS net,
           SUM(refund_amount)               AS refunds,
           SUM(shipping)                    AS shipping_charged,
           SUM(shipping_label_cost)         AS shipping_cost,
           SUM(payment_fees)                AS fees,
           SUM(product_cost)                AS cogs,
           SUM(total_sales)                 AS total,
           AVG(is_returned) FILTER (WHERE sales_channel = 'online_store') AS return_rate,
           AVG(days_to_ship)                AS avg_days_to_ship
    FROM core_orders),
l AS (SELECT SUM(quantity) AS units FROM core_order_lines),
s AS (SELECT COUNT(*) AS sessions, SUM(added_to_cart) AS carts,
             SUM(reached_checkout) AS checkouts, SUM(completed_checkout) AS completed
      FROM core_sessions),
a AS (SELECT SUM(amount_spent) AS spend, SUM(impressions) AS impressions FROM core_meta_ads),
c AS (SELECT COUNT(*) AS customers, AVG(orders) AS orders_per_customer FROM core_customers),
paid AS (SELECT SUM(total_sales) AS paid_rev FROM core_orders WHERE traffic_source = 'meta_paid'),
gaps AS (
    SELECT AVG(gap) AS avg_days_between_orders FROM (
        SELECT JULIANDAY(order_date) - JULIANDAY(LAG(order_date) OVER
               (PARTITION BY customer_id ORDER BY created_at)) AS gap
        FROM core_orders WHERE customer_id <> 'UNKNOWN') WHERE gap IS NOT NULL)
SELECT
    -- conversion
    ROUND(o.total / s.sessions, 2)                                   AS revenue_per_session,
    ROUND(100.0 * (1 - 1.0 * s.completed / s.carts), 1)              AS cart_abandonment_pct,
    ROUND(100.0 * s.completed / s.checkouts, 1)                      AS checkout_completion_pct,
    -- acquisition
    ROUND(a.spend / c.customers, 2)                                  AS blended_cac,
    ROUND(o.total / a.spend, 2)                                      AS mer,
    ROUND(1000.0 * a.spend / a.impressions, 2)                       AS cpm,
    ROUND(100.0 * paid.paid_rev / o.total, 1)                        AS paid_revenue_share_pct,
    -- order economics
    ROUND(1.0 * l.units / o.orders, 2)                               AS units_per_transaction,
    ROUND(100.0 * o.discounts / o.gross, 1)                          AS discount_rate_pct,
    -- profitability
    ROUND(100.0 * (o.net - o.cogs) / o.net, 1)                       AS gross_margin_pct,
    ROUND(o.net / (o.net - o.cogs), 2)                               AS breakeven_roas,
    ROUND((o.net - o.refunds - o.cogs + o.shipping_charged - o.shipping_cost
           - o.fees - a.spend) / o.orders, 2)                        AS contribution_margin_per_order,
    -- customers
    ROUND(c.orders_per_customer, 2)                                  AS orders_per_customer,
    ROUND((o.net - o.refunds) / o.orders * c.orders_per_customer
          * (o.net - o.cogs) / o.net, 2)                             AS clv_90d,
    ROUND(((o.net - o.refunds) / o.orders * c.orders_per_customer
          * (o.net - o.cogs) / o.net) / (a.spend / c.customers), 2)  AS clv_to_cac,
    ROUND(gaps.avg_days_between_orders, 1)                           AS avg_days_between_orders,
    -- operations
    ROUND(100.0 * o.return_rate, 1)                                  AS return_rate_pct,
    ROUND(o.avg_days_to_ship, 1)                                     AS avg_days_to_ship
FROM o, l, s, a, c, paid, gaps;

DROP VIEW IF EXISTS cohort_retention;
CREATE VIEW cohort_retention AS
WITH activity AS (
    SELECT DISTINCT c.cohort_month, o.customer_id,
           (CAST(STRFTIME('%Y', o.order_date) AS INT) * 12 + CAST(STRFTIME('%m', o.order_date) AS INT))
         - (CAST(SUBSTR(c.cohort_month, 1, 4) AS INT) * 12 + CAST(SUBSTR(c.cohort_month, 6, 2) AS INT))
           AS month_offset
    FROM core_orders o JOIN core_customers c ON c.customer_id = o.customer_id),
sizes AS (SELECT cohort_month, COUNT(*) AS cohort_size FROM core_customers GROUP BY cohort_month)
SELECT a.cohort_month, s.cohort_size, a.month_offset,
       COUNT(*) AS active_customers,
       ROUND(100.0 * COUNT(*) / s.cohort_size, 1) AS retention_pct
FROM activity a JOIN sizes s ON s.cohort_month = a.cohort_month
GROUP BY a.cohort_month, a.month_offset
ORDER BY a.cohort_month, a.month_offset;

DROP VIEW IF EXISTS inventory_sell_through;
CREATE VIEW inventory_sell_through AS
SELECT p.product_name, p.units_received,
       COALESCE(SUM(l.quantity), 0)                                     AS units_sold,
       ROUND(100.0 * COALESCE(SUM(l.quantity), 0) / p.units_received, 1) AS sell_through_pct,
       ROUND(100.0 * (p.unit_price - p.unit_cost) / p.unit_price, 1)     AS unit_margin_pct
FROM core_products p LEFT JOIN core_order_lines l ON l.product_id = p.product_id
GROUP BY p.product_id ORDER BY sell_through_pct DESC;

DROP VIEW IF EXISTS monthly_kpis;
CREATE VIEW monthly_kpis AS
SELECT STRFTIME('%Y-%m', o.order_date)                           AS month,
       COUNT(*)                                                  AS orders,
       ROUND(SUM(o.total_sales), 2)                              AS total_sales,
       ROUND(SUM(o.net_sales - o.refund_amount - o.product_cost + o.shipping
                 - o.shipping_label_cost - o.payment_fees), 2)   AS contribution_before_ads,
       ROUND(a.spend, 2)                                         AS ad_spend
FROM core_orders o
LEFT JOIN (SELECT STRFTIME('%Y-%m', ad_date) AS m, SUM(amount_spent) AS spend
           FROM core_meta_ads GROUP BY m) a ON a.m = STRFTIME('%Y-%m', o.order_date)
GROUP BY month ORDER BY month;
