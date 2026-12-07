-- CORE LAYER: cleaned, typed, de-duplicated tables built from the raw layer.

DROP TABLE IF EXISTS core_orders;
CREATE TABLE core_orders AS
WITH ranked AS (
    SELECT r.*,
           ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY created_at) AS rn
    FROM raw_orders r
)
SELECT
    CAST(order_id AS INTEGER)                         AS order_id,
    DATE(created_at)                                  AS order_date,
    created_at,
    COALESCE(customer_id, 'UNKNOWN')                  AS customer_id,
    sales_channel,
    traffic_source,
    device_type,
    ROUND(gross_sales, 2)                             AS gross_sales,
    ROUND(discounts, 2)                               AS discounts,
    ROUND(gross_sales - discounts, 2)                 AS net_sales,
    ROUND(shipping, 2)                                AS shipping,
    ROUND(taxes, 2)                                   AS taxes,
    -- recompute the total from its parts instead of trusting the export
    ROUND(gross_sales - discounts + shipping + taxes, 2) AS total_sales,
    ROUND(total_sales, 2)                             AS total_sales_reported,
    CAST(is_returning_customer AS INTEGER)            AS is_returning_customer,
    CAST(fulfilled AS INTEGER)                        AS fulfilled,
    DATE(shipped_at)                                  AS shipped_date,
    CASE WHEN shipped_at IS NOT NULL
         THEN JULIANDAY(DATE(shipped_at)) - JULIANDAY(DATE(created_at)) END AS days_to_ship,
    ROUND(shipping_label_cost, 2)                     AS shipping_label_cost,
    ROUND(payment_fees, 2)                            AS payment_fees,
    CAST(is_returned AS INTEGER)                      AS is_returned,
    ROUND(refund_amount, 2)                           AS refund_amount,
    (SELECT ROUND(SUM(l.quantity * p.unit_cost), 2)
       FROM raw_order_lines l JOIN raw_products p ON p.product_id = l.product_id
      WHERE l.order_id = ranked.order_id)             AS product_cost
FROM ranked
WHERE rn = 1;

DROP TABLE IF EXISTS core_order_lines;
CREATE TABLE core_order_lines AS
SELECT CAST(order_id AS INTEGER) AS order_id, line_number, product_id, product_name,
       variant, quantity, unit_price, line_gross
FROM raw_order_lines;

DROP TABLE IF EXISTS core_sessions;
CREATE TABLE core_sessions AS
SELECT DISTINCT session_id, DATE(session_date) AS session_date, traffic_source,
       device_type, region, added_to_cart, reached_checkout, completed_checkout
FROM raw_sessions;

DROP TABLE IF EXISTS core_meta_ads;
CREATE TABLE core_meta_ads AS
SELECT DATE(date) AS ad_date, campaign, ad_name, amount_spent, impressions,
       link_clicks, purchases, purchase_value
FROM raw_meta_ads;

DROP TABLE IF EXISTS core_products;
CREATE TABLE core_products AS
SELECT p.product_id, p.product_name, p.unit_price, p.unit_cost, i.units_received
FROM raw_products p LEFT JOIN raw_inventory_receipts i ON i.product_id = p.product_id;

-- first order per customer (used for CAC and cohorts)
DROP TABLE IF EXISTS core_customers;
CREATE TABLE core_customers AS
SELECT customer_id,
       MIN(order_date)                         AS first_order_date,
       STRFTIME('%Y-%m', MIN(order_date))      AS cohort_month,
       COUNT(*)                                AS orders,
       ROUND(SUM(net_sales - refund_amount), 2) AS net_revenue
FROM core_orders
WHERE customer_id <> 'UNKNOWN'
GROUP BY customer_id;
