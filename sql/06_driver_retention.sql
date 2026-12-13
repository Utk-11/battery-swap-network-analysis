-- 06. Do stock-outs drive drivers away? July sign-ups, grouped by how many
--     stock-outs they hit in their first 14 days, and the share still using
--     the network 60 days after signing up.
WITH july_joiners AS (
    SELECT driver_id, signup_date, churn_date
    FROM drivers
    WHERE signup_date BETWEEN '2026-07-01' AND '2026-07-31'
),
early AS (
    SELECT j.driver_id,
           SUM(CASE WHEN w.status = 'stockout'
                     AND julianday(substr(w.requested_at, 1, 10)) - julianday(j.signup_date) < 14
                    THEN 1 ELSE 0 END) AS stockouts_first_14d
    FROM july_joiners j
    LEFT JOIN swaps w ON w.driver_id = j.driver_id
    GROUP BY j.driver_id
)
SELECT CASE WHEN e.stockouts_first_14d = 0 THEN '0'
            WHEN e.stockouts_first_14d = 1 THEN '1'
            ELSE '2 or more' END                                       AS stockouts_in_first_14_days,
       COUNT(*)                                                        AS drivers,
       ROUND(100.0 * SUM(CASE WHEN j.churn_date IS NULL
                               OR julianday(j.churn_date) - julianday(j.signup_date) >= 60
                              THEN 1 ELSE 0 END) / COUNT(*), 1)        AS still_active_after_60_days_pct
FROM early e
JOIN july_joiners j ON j.driver_id = e.driver_id
GROUP BY stockouts_in_first_14_days
ORDER BY stockouts_in_first_14_days;
