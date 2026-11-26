-- Do deals closed in the last two weeks of a quarter give away more price?
CREATE OR REPLACE TABLE quarter_end_discounts AS
SELECT CASE WHEN quarter_end THEN 'Last 2 weeks of quarter' ELSE 'Rest of quarter' END AS timing,
       COUNT(*) AS deals,
       ROUND(AVG(discount_pct), 1) AS avg_discount_pct,
       ROUND(SUM(net_arr) / SUM(list_arr), 3) AS price_realization
FROM deal_view GROUP BY 1 ORDER BY 1;
