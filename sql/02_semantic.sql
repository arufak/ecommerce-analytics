-- SEMANTIC LAYER: business-ready views that the dashboard reads.

DROP VIEW IF EXISTS kpi_summary;
CREATE VIEW kpi_summary AS
SELECT
    (SELECT ROUND(SUM(gross_sales), 2) FROM core_orders)                       AS gross_sales,
    (SELECT ROUND(SUM(discounts), 2)   FROM core_orders)                       AS discounts,
    (SELECT ROUND(SUM(net_sales), 2)   FROM core_orders)                       AS net_sales,
    (SELECT ROUND(SUM(total_sales), 2) FROM core_orders)                       AS total_sales,
    (SELECT COUNT(*) FROM core_orders)                                         AS orders,
    (SELECT ROUND(AVG(total_sales), 2) FROM core_orders)                       AS avg_order_value,
    (SELECT ROUND(100.0 * AVG(fulfilled), 1) FROM core_orders)                 AS fulfillment_rate_pct,
    (SELECT ROUND(100.0 * AVG(is_returning_customer), 1) FROM core_orders)     AS returning_customer_pct,
    (SELECT COUNT(*) FROM core_sessions)                                       AS sessions,
    (SELECT ROUND(100.0 * SUM(completed_checkout) / COUNT(*), 2) FROM core_sessions) AS conversion_rate_pct,
    (SELECT ROUND(SUM(amount_spent), 2) FROM core_meta_ads)                    AS ad_spend,
    (SELECT ROUND(SUM(purchase_value) / SUM(amount_spent), 2) FROM core_meta_ads) AS roas,
    (SELECT ROUND(SUM(amount_spent) / NULLIF(SUM(purchases), 0), 2) FROM core_meta_ads) AS cost_per_purchase;

DROP VIEW IF EXISTS daily_kpis;
CREATE VIEW daily_kpis AS
SELECT s.session_date AS day,
       s.sessions,
       COALESCE(o.orders, 0)                                   AS orders,
       COALESCE(o.total_sales, 0)                              AS total_sales,
       ROUND(100.0 * s.completed / s.sessions, 2)              AS conversion_rate_pct,
       ROUND(o.total_sales * 1.0 / NULLIF(o.orders, 0), 2)     AS avg_order_value
FROM (SELECT session_date, COUNT(*) AS sessions, SUM(completed_checkout) AS completed
      FROM core_sessions GROUP BY session_date) s
LEFT JOIN (SELECT order_date, COUNT(*) AS orders, SUM(total_sales) AS total_sales
           FROM core_orders GROUP BY order_date) o
       ON o.order_date = s.session_date
ORDER BY day;

DROP VIEW IF EXISTS funnel;
CREATE VIEW funnel AS
SELECT 1 AS step, 'Sessions' AS stage, COUNT(*) AS n FROM core_sessions
UNION ALL SELECT 2, 'Added to cart',      SUM(added_to_cart)      FROM core_sessions
UNION ALL SELECT 3, 'Reached checkout',   SUM(reached_checkout)   FROM core_sessions
UNION ALL SELECT 4, 'Completed checkout', SUM(completed_checkout) FROM core_sessions;

DROP VIEW IF EXISTS source_performance;
CREATE VIEW source_performance AS
SELECT s.traffic_source,
       COUNT(*)                                              AS sessions,
       SUM(s.completed_checkout)                             AS orders,
       ROUND(100.0 * SUM(s.completed_checkout) / COUNT(*), 2) AS conversion_rate_pct,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM core_sessions), 1) AS share_of_sessions_pct
FROM core_sessions s
GROUP BY s.traffic_source
ORDER BY sessions DESC;

DROP VIEW IF EXISTS channel_sales;
CREATE VIEW channel_sales AS
SELECT sales_channel, COUNT(*) AS orders, ROUND(SUM(total_sales), 2) AS total_sales,
       ROUND(100.0 * SUM(total_sales) / (SELECT SUM(total_sales) FROM core_orders), 1) AS share_pct
FROM core_orders GROUP BY sales_channel;

DROP VIEW IF EXISTS product_sales;
CREATE VIEW product_sales AS
SELECT product_name, SUM(quantity) AS units, ROUND(SUM(line_gross), 2) AS gross_sales,
       ROUND(100.0 * SUM(line_gross) / (SELECT SUM(line_gross) FROM core_order_lines), 1) AS share_pct
FROM core_order_lines GROUP BY product_name ORDER BY gross_sales DESC;

DROP VIEW IF EXISTS device_sessions;
CREATE VIEW device_sessions AS
SELECT device_type, COUNT(*) AS sessions,
       ROUND(100.0 * SUM(completed_checkout) / COUNT(*), 2) AS conversion_rate_pct
FROM core_sessions GROUP BY device_type ORDER BY sessions DESC;

DROP VIEW IF EXISTS region_sessions;
CREATE VIEW region_sessions AS
SELECT region, COUNT(*) AS sessions FROM core_sessions GROUP BY region ORDER BY sessions DESC;

DROP VIEW IF EXISTS ad_creative_performance;
CREATE VIEW ad_creative_performance AS
SELECT ad_name,
       ROUND(SUM(amount_spent), 2)                                   AS spend,
       SUM(impressions)                                              AS impressions,
       SUM(link_clicks)                                              AS clicks,
       ROUND(100.0 * SUM(link_clicks) / SUM(impressions), 2)         AS ctr_pct,
       ROUND(SUM(amount_spent) / NULLIF(SUM(link_clicks), 0), 2)     AS cpc,
       SUM(purchases)                                                AS purchases,
       ROUND(SUM(amount_spent) / NULLIF(SUM(purchases), 0), 2)       AS cost_per_purchase,
       ROUND(SUM(purchase_value) / NULLIF(SUM(amount_spent), 0), 2)  AS roas
FROM core_meta_ads GROUP BY ad_name;
