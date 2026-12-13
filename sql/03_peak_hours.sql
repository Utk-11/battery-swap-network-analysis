-- 03. When do stock-outs happen? Requests and stock-outs by hour of the day.
SELECT CAST(substr(requested_at, 12, 2) AS INTEGER)                     AS hour,
       COUNT(*)                                                         AS requests,
       SUM(CASE WHEN status = 'stockout' THEN 1 ELSE 0 END)             AS stockouts,
       ROUND(100.0 * SUM(CASE WHEN status = 'stockout' THEN 1 ELSE 0 END) / COUNT(*), 1)
                                                                        AS stockout_pct
FROM swaps
GROUP BY hour
ORDER BY hour;
