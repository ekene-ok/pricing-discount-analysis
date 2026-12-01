-- Discount and renewal by rep (adjusted for segment and timing in run_analysis.py).
CREATE OR REPLACE TABLE rep_discounts AS
SELECT rep_id, COUNT(*) AS deals,
       ROUND(AVG(discount_pct), 1) AS avg_discount_pct,
       ROUND(AVG(renewed_at_12_months::INT), 3) AS renewal_rate
FROM deal_view GROUP BY rep_id ORDER BY avg_discount_pct DESC, rep_id;
