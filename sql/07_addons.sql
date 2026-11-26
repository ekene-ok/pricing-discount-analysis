-- Add-on attach rates, and renewal by how many add-ons an account bought.
CREATE OR REPLACE TABLE addon_attach AS
SELECT 'Analytics' AS add_on, ROUND(AVG(has_analytics::INT), 3) AS attach_rate FROM deal_view
UNION ALL SELECT 'Billing', ROUND(AVG(has_billing::INT), 3) FROM deal_view
UNION ALL SELECT 'Telehealth', ROUND(AVG(has_telehealth::INT), 3) FROM deal_view
UNION ALL SELECT 'AI documentation', ROUND(AVG(has_ai_documentation::INT), 3) FROM deal_view
ORDER BY attach_rate DESC;

CREATE OR REPLACE TABLE renewal_by_addons AS
SELECT CASE WHEN n_addons = 0 THEN 'Core only' WHEN n_addons = 1 THEN '1 add-on' ELSE '2 or more' END AS package,
       COUNT(*) AS deals,
       ROUND(AVG(renewed_at_12_months::INT), 3) AS renewal_rate,
       ROUND(SUM(net_arr) / 1e6, 2) AS net_arr_millions
FROM deal_view GROUP BY 1
ORDER BY CASE package WHEN 'Core only' THEN 1 WHEN '1 add-on' THEN 2 ELSE 3 END;
