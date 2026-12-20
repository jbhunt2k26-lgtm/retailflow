-- RetailFlow Day 1: SQL practice on your own Olist data (schema: source)
-- Write each query yourself first. Check against the hint only after trying.

-- 0. Sanity checks: row counts per table (you will reuse this idea for monitoring)
SELECT 'orders' AS tbl, COUNT(*) FROM source.orders
UNION ALL SELECT 'order_items', COUNT(*) FROM source.order_items
UNION ALL SELECT 'customers',   COUNT(*) FROM source.customers
UNION ALL SELECT 'products',    COUNT(*) FROM source.products
UNION ALL SELECT 'payments',    COUNT(*) FROM source.order_payments;

-- 1. JOIN + GROUP BY: revenue per product category, top 10
--    Hint: order_items -> products, SUM(price), ORDER BY ... LIMIT 10

-- 2. HAVING: customer states with more than 1,000 delivered orders
--    Hint: orders JOIN customers, WHERE order_status = 'delivered', HAVING COUNT(*) > 1000

-- 3. ROW_NUMBER: each customer's most recent order
--    Hint: PARTITION BY customer_unique_id ORDER BY order_purchase_timestamp DESC, keep rn = 1

-- 4. RANK vs DENSE_RANK: rank sellers by revenue inside each state; show both ranks side by side
--    Interview: explain what happens to the ranks when two sellers tie

-- 5. Deduplication: are there duplicate (order_id, payment_sequential) rows in order_payments?
--    Write the query that finds them, then the query that keeps one row per key

-- 6. Running total: monthly revenue and cumulative revenue
--    Hint: DATE_TRUNC('month', ...), then SUM(...) OVER (ORDER BY month)

-- 7. LAG: month-over-month revenue change in percent
--    Hint: LAG(revenue) OVER (ORDER BY month)

-- 8. Second highest: the product with the second-highest total revenue
--    Do it two ways: with DENSE_RANK, and without a window function

-- 9. Streak (classic interview question): longest run of consecutive days with at least one order
--    Hint: date - ROW_NUMBER() OVER (ORDER BY date) gives the same value inside a streak

-- 10. Data quality: delivered orders with no delivery date, or delivered before purchase
--     These are the checks you will automate on Day 15
