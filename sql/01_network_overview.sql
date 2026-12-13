-- 01. Network overview by month: how much demand came in, how much was served,
--     and how much was lost to stock-outs (no charged battery within 20 minutes).
SELECT substr(requested_at, 1, 7)                                       AS month,
       COUNT(*)                                                         AS swap_requests,
       SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END)            AS completed,
       SUM(CASE WHEN status = 'stockout'  THEN 1 ELSE 0 END)            AS stockouts,
       ROUND(100.0 * SUM(CASE WHEN status = 'stockout' THEN 1 ELSE 0 END) / COUNT(*), 1)
                                                                        AS stockout_pct,
       SUM(CASE WHEN status = 'completed' THEN price_rs ELSE 0 END)     AS revenue_rs,
       SUM(CASE WHEN status = 'stockout'  THEN price_rs ELSE 0 END)     AS lost_revenue_rs,
       COUNT(DISTINCT driver_id)                                        AS active_drivers
FROM swaps
GROUP BY month
ORDER BY month;
