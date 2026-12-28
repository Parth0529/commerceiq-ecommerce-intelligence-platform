CREATE OR REPLACE VIEW commerceiq.delivered AS
SELECT * FROM commerceiq.orders
WHERE month BETWEEN '2017-01' AND '2018-07' AND status='delivered';

CREATE OR REPLACE VIEW commerceiq.monthly AS
WITH totals AS (
    SELECT month, SUM(gmv)/100.0 AS gmv_brl, COUNT(*) AS orders,
           COUNT(DISTINCT buyer_key) AS buyers,
           AVG(gmv)/100 AS avg_basket_brl,
           AVG((late_days<=0)::int) AS on_time_rate
      FROM commerceiq.delivered GROUP BY month
)
SELECT *, gmv_brl/NULLIF(LAG(gmv_brl) OVER w,0)-1 AS mom,
          gmv_brl/NULLIF(LAG(gmv_brl,12) OVER w,0)-1 AS yoy,
          SUM(gmv_brl) OVER w AS running_gmv_brl
  FROM totals WINDOW w AS (ORDER BY month);

CREATE OR REPLACE VIEW commerceiq.category_mix AS
WITH totals AS (
  SELECT i.category, SUM(i.value_cents)/100.0 AS gmv_brl,
         COUNT(*) AS units, COUNT(DISTINCT order_key) AS orders
  FROM commerceiq.delivered d JOIN commerceiq.items i USING(order_key)
  GROUP BY i.category
)
SELECT *, DENSE_RANK() OVER(ORDER BY gmv_brl DESC) AS value_rank,
    SUM(gmv_brl) OVER(ORDER BY gmv_brl DESC, category)/NULLIF(SUM(gmv_brl) OVER(),0) AS cumulative_share
FROM totals;

CREATE OR REPLACE VIEW commerceiq.buyer_rfm AS
WITH buyer AS (
    SELECT buyer_key, DATE '2018-08-01'-MAX(purchased) AS recency,
           COUNT(*) AS frequency, SUM(gmv)/100.0 AS monetary_brl
    FROM commerceiq.delivered GROUP BY buyer_key
), cut AS (
    SELECT percentile_cont(.75) WITHIN GROUP(ORDER BY monetary_brl) AS q3 FROM buyer
)
SELECT b.*, CASE
    WHEN frequency>1 AND recency<=90 THEN 'Active repeat'
    WHEN frequency>1 THEN 'Lapsed repeat'
    WHEN recency<=90 AND monetary_brl>=q3 THEN 'Recent high value'
    WHEN recency<=90 THEN 'Recent first order'
    WHEN monetary_brl>=q3 THEN 'Lapsed high value'
    ELSE 'Lapsed first order' END AS segment
FROM buyer b CROSS JOIN cut;

-- A zero represents a fully observed month without any returning buyers.
CREATE OR REPLACE VIEW commerceiq.cohort_retention AS
WITH activity AS (
    SELECT DISTINCT buyer_key, date_trunc('month',purchased)::date AS period_start
    FROM commerceiq.delivered
), base AS (
    SELECT buyer_key,period_start,MIN(period_start) OVER(PARTITION BY buyer_key) AS cohort FROM activity
), sizes AS (
    SELECT cohort,COUNT(*) AS buyers FROM base WHERE period_start=cohort GROUP BY cohort
), counts AS (
    SELECT cohort,period_start,COUNT(*) AS active FROM base GROUP BY cohort,period_start
)
SELECT s.cohort, g.m::date AS period_start,s.buyers,COALESCE(c.active,0) AS active,
       COALESCE(c.active,0)::numeric/s.buyers AS retention
FROM sizes s CROSS JOIN LATERAL generate_series(s.cohort::timestamp,TIMESTAMP '2018-07-01',INTERVAL '1 month') AS g(m)
LEFT JOIN counts c ON s.cohort=c.cohort AND g.m=c.period_start;

CREATE OR REPLACE VIEW commerceiq.service_levels AS
SELECT state,region,COUNT(*) AS delivered,COUNT(late_days) AS measured,
       COUNT(*) FILTER(WHERE late_days>0) AS late,
       AVG((late_days<=0)::int) AS on_time_rate,
       percentile_cont(.5) WITHIN GROUP(ORDER BY cycle_days) AS p50_days,
       percentile_cont(.9) WITHIN GROUP(ORDER BY cycle_days) AS p90_days,
       AVG((stars<=2)::int) FILTER(WHERE late_days>0) AS low_rating_late,
       AVG((stars<=2)::int) FILTER(WHERE late_days<=0) AS low_rating_on_time
FROM commerceiq.delivered GROUP BY state,region;

-- Aggregate independently first. Joining both sets of child rows directly multiplies money.
CREATE OR REPLACE VIEW commerceiq.reconciliation AS
WITH lines AS (
    SELECT order_key,SUM(value_cents) AS merchandise,SUM(freight_cents) AS shipping
    FROM commerceiq.items GROUP BY order_key
), tender AS (
    SELECT order_key,SUM(amount_cents) AS amount FROM commerceiq.payments GROUP BY order_key
)
SELECT d.order_key, d.month, d.gmv-COALESCE(l.merchandise,0) AS item_gap,
       d.freight-COALESCE(l.shipping,0) AS freight_gap,
       d.paid-COALESCE(t.amount,0) AS payment_gap,
       d.paid-d.gmv-d.freight AS source_difference
FROM commerceiq.delivered d LEFT JOIN lines l USING(order_key) LEFT JOIN tender t USING(order_key);
