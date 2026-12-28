-- Run in psql or a SQL editor after loading the snapshot. Each query is read-only.
SELECT * FROM commerceiq.monthly ORDER BY month;
SELECT * FROM commerceiq.category_mix ORDER BY value_rank LIMIT 12;
SELECT segment, COUNT(*) AS buyers, SUM(monetary_brl) AS gmv
FROM commerceiq.buyer_rfm GROUP BY segment ORDER BY gmv DESC;
SELECT * FROM commerceiq.cohort_retention ORDER BY cohort,period_start;
SELECT * FROM commerceiq.service_levels WHERE measured>=100 ORDER BY late DESC;
SELECT COUNT(*) FILTER (WHERE item_gap<>0 OR freight_gap<>0 OR payment_gap<>0) AS broken_rollups,
       COUNT(*) FILTER (WHERE source_difference<>0) AS source_exceptions
FROM commerceiq.reconciliation;

-- Rank sellers inside each category while retaining ties.
WITH sellers AS (
 SELECT category,seller_key,SUM(value_cents)/100.0 AS value_brl
 FROM commerceiq.items JOIN commerceiq.delivered USING(order_key)
 GROUP BY category,seller_key
), top_sellers AS (
 SELECT *,DENSE_RANK() OVER(PARTITION BY category ORDER BY value_brl DESC) AS pos FROM sellers
)
SELECT * FROM top_sellers WHERE pos<=3 ORDER BY category,pos;
