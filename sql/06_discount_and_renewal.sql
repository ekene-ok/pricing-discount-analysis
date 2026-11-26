-- Does a deeper discount buy a customer who stays?
CREATE OR REPLACE TABLE renewal_by_discount AS
SELECT CASE WHEN discount_pct <= 10 THEN '0 to 10%'
            WHEN discount_pct <= 20 THEN '11 to 20%'
            WHEN discount_pct <= 30 THEN '21 to 30%'
            ELSE 'Over 30%' END AS discount_band,
       COUNT(*) AS deals,
       ROUND(AVG(renewed_at_12_months::INT), 3) AS renewal_rate
FROM deal_view GROUP BY 1 ORDER BY 1;
