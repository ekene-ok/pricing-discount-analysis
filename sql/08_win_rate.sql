-- Every opportunity, won or lost, with the discount on the table. Lost deals only exist in this file,
-- because the deal view above holds closed-won deals.
CREATE OR REPLACE VIEW opportunities AS
SELECT deal_id, close_date, rep_id, segment, list_arr, discount_pct, competitive, TRUE AS won FROM deals
UNION ALL
SELECT deal_id, close_date, rep_id, segment, list_arr, discount_pct, competitive, FALSE AS won FROM lost_deals;

-- Win rate by discount band, with and without a competitor in the deal
CREATE OR REPLACE TABLE win_rate_by_discount AS
SELECT CASE WHEN competitive THEN 'Competitor in the deal' ELSE 'No competitor' END AS deal_type,
       CASE WHEN discount_pct <= 10 THEN '0 to 10%'
            WHEN discount_pct <= 20 THEN '11 to 20%'
            WHEN discount_pct <= 30 THEN '21 to 30%'
            ELSE 'Over 30%' END AS discount_band,
       COUNT(*) AS opportunities,
       ROUND(AVG(won::INT), 3) AS win_rate
FROM opportunities GROUP BY 1, 2 ORDER BY 1, 2;
