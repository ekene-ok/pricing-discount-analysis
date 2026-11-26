-- From list price to what Tidewell actually books, overall and by segment.
CREATE OR REPLACE TABLE price_waterfall AS
SELECT 'All deals' AS segment, COUNT(*) AS deals,
       ROUND(SUM(list_arr) / 1e6, 2) AS list_arr_millions,
       ROUND(SUM(list_arr - net_arr) / 1e6, 2) AS discount_millions,
       ROUND(SUM(net_arr) / 1e6, 2) AS net_arr_millions,
       ROUND(SUM(net_arr) / SUM(list_arr), 3) AS price_realization
FROM deal_view
UNION ALL
SELECT segment, COUNT(*), ROUND(SUM(list_arr) / 1e6, 2), ROUND(SUM(list_arr - net_arr) / 1e6, 2),
       ROUND(SUM(net_arr) / 1e6, 2), ROUND(SUM(net_arr) / SUM(list_arr), 3)
FROM deal_view GROUP BY segment
ORDER BY list_arr_millions DESC;
