-- BASQA: SQL queries that answer business questions (Part 3)
-- Each block starts with "-- Q<n>: <business question>".
-- The Streamlit app reads this file and runs each query on the "SQL queries" page.
-- Cancelled orders are excluded from sales figures.

-- Q1: How long does it take to process an order, and did it improve after the system pilot (1 Sep 2026)?
SELECT
    CASE WHEN created_at < '2026-09-01' THEN '1. Before pilot (manual WhatsApp queue)'
         ELSE '2. After pilot (automatic orders)' END                     AS period,
    COUNT(*)                                                             AS orders,
    ROUND(AVG((julianday(confirmed_at) - julianday(created_at)) * 24), 1) AS avg_hours_to_confirm,
    ROUND(AVG((julianday(shipped_at)   - julianday(created_at)) * 24), 1) AS avg_hours_to_ship
FROM orders
WHERE shipped_at IS NOT NULL
GROUP BY period
ORDER BY period;

-- Q2: Which drops sold best? Sell-through rate per drop (units sold / units produced)
WITH sold AS (
    SELECT p.drop_id, SUM(oi.quantity) AS units_sold
    FROM order_items oi
    JOIN orders o   ON o.order_id = oi.order_id AND o.status <> 'Cancelled'
    JOIN products p ON p.product_id = oi.product_id
    GROUP BY p.drop_id
), left_over AS (
    SELECT p.drop_id, SUM(i.quantity - i.reserved) AS units_available
    FROM inventory i
    JOIN products p ON p.product_id = i.product_id
    GROUP BY p.drop_id
)
SELECT d.name                                                        AS drop_name,
       d.release_date,
       s.units_sold,
       l.units_available,
       ROUND(100.0 * s.units_sold / (s.units_sold + l.units_available), 1) AS sell_through_pct
FROM drops d
JOIN sold s      ON s.drop_id = d.drop_id
JOIN left_over l ON l.drop_id = d.drop_id
ORDER BY d.release_date;

-- Q3: Which sizes run out most often? Stock-out rate by size (share of product-size items with 0 available)
WITH by_variant AS (
    SELECT product_id, size, SUM(quantity - reserved) AS available
    FROM inventory
    GROUP BY product_id, size
)
SELECT size,
       COUNT(*)                                          AS product_sizes,
       SUM(available = 0)                                AS sold_out,
       ROUND(100.0 * SUM(available = 0) / COUNT(*), 1)   AS stock_out_rate_pct,
       SUM(available)                                    AS units_left
FROM by_variant
GROUP BY size
ORDER BY CASE size WHEN 'XS' THEN 1 WHEN 'S' THEN 2 WHEN 'M' THEN 3 WHEN 'L' THEN 4
                   WHEN 'XL' THEN 5 WHEN 'XXL' THEN 6 ELSE 7 END;

-- Q4: How many buyers come back? Repeat-customer rate (2+ orders)
WITH per_customer AS (
    SELECT customer_id, COUNT(*) AS n_orders
    FROM orders
    WHERE status <> 'Cancelled'
    GROUP BY customer_id
)
SELECT COUNT(*)                                       AS buyers,
       SUM(n_orders >= 2)                             AS repeat_buyers,
       ROUND(100.0 * SUM(n_orders >= 2) / COUNT(*), 1) AS repeat_rate_pct,
       ROUND(AVG(n_orders), 2)                        AS avg_orders_per_buyer
FROM per_customer;

-- Q5: Which sales channel brings the most money? Revenue and average order value by channel
SELECT channel,
       COUNT(*)                                                         AS orders,
       SUM(total_amount)                                                AS revenue_kzt,
       ROUND(AVG(total_amount))                                         AS avg_order_value_kzt,
       ROUND(100.0 * SUM(total_amount) /
             (SELECT SUM(total_amount) FROM orders WHERE status <> 'Cancelled'), 1) AS revenue_share_pct
FROM orders
WHERE status <> 'Cancelled'
GROUP BY channel
ORDER BY revenue_kzt DESC;

-- Q6: Who are our most loyal customers? Top 10 by total spent (early-access list for the next drop, FR-7)
SELECT c.full_name,
       c.city,
       c.loyalty_level,
       COUNT(o.order_id)   AS orders,
       SUM(o.total_amount) AS total_spent_kzt,
       c.loyalty_points,
       MAX(o.created_at)   AS last_order
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id AND o.status <> 'Cancelled'
GROUP BY c.customer_id
ORDER BY total_spent_kzt DESC
LIMIT 10;

-- Q7: What must be restocked or moved today? Low-stock alert (2 or fewer units available)
SELECT p.name     AS product,
       i.size,
       l.name     AS location,
       i.quantity AS on_hand,
       i.reserved,
       i.quantity - i.reserved AS available
FROM inventory i
JOIN products p  ON p.product_id = i.product_id
JOIN locations l ON l.location_id = i.location_id
JOIN drops d     ON d.drop_id = p.drop_id
WHERE i.quantity - i.reserved <= 2
  AND d.release_date >= '2026-09-01'      -- current drops only
ORDER BY available, p.name, i.size;

-- Q8: Which size sells most in each category? (input for production planning of the next drop)
SELECT p.category,
       oi.size,
       SUM(oi.quantity) AS units_sold,
       ROUND(100.0 * SUM(oi.quantity) /
             SUM(SUM(oi.quantity)) OVER (PARTITION BY p.category), 1) AS share_of_category_pct
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id AND o.status <> 'Cancelled'
JOIN products p ON p.product_id = oi.product_id
WHERE oi.size <> 'ONE'
GROUP BY p.category, oi.size
ORDER BY p.category, units_sold DESC;
