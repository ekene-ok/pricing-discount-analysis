-- One row per deal: price, discount, timing, add-ons and the renewal outcome.
CREATE OR REPLACE VIEW deal_view AS
WITH addons AS (
    SELECT deal_id,
           COUNT(*) FILTER (WHERE product <> 'core')               AS n_addons,
           BOOL_OR(product = 'analytics')                          AS has_analytics,
           BOOL_OR(product = 'billing')                            AS has_billing,
           BOOL_OR(product = 'telehealth')                         AS has_telehealth,
           BOOL_OR(product = 'ai_documentation')                   AS has_ai_documentation
    FROM deal_lines GROUP BY deal_id
)
SELECT
    d.*,
    a.n_addons, a.has_analytics, a.has_billing, a.has_telehealth, a.has_ai_documentation,
    DATE_DIFF('day', d.close_date,
              CAST(DATE_TRUNC('quarter', d.close_date) + INTERVAL 3 MONTH - INTERVAL 1 DAY AS DATE)) < 14 AS quarter_end,
    r.renewed_at_12_months
FROM deals d
JOIN addons a USING (deal_id)
JOIN renewals r USING (deal_id);
