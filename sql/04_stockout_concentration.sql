-- 04. Where are swaps lost? The 10 stations with the most stock-outs, and the
--     running share of all stock-outs they account for.
WITH lost AS (
    SELECT station_id,
           COUNT(*)      AS stockouts,
           SUM(price_rs) AS lost_revenue_rs
    FROM swaps
    WHERE status = 'stockout'
    GROUP BY station_id
),
ranked AS (
    SELECT station_id, stockouts, lost_revenue_rs,
           ROW_NUMBER() OVER (ORDER BY stockouts DESC)   AS rnk,
           1.0 * stockouts / SUM(stockouts) OVER ()      AS share
    FROM lost
)
SELECT rnk, station_id, stockouts, lost_revenue_rs,
       ROUND(100 * share, 1)                                  AS share_pct,
       ROUND(100 * SUM(share) OVER (ORDER BY rnk), 1)         AS cumulative_pct
FROM ranked
ORDER BY rnk
LIMIT 10;
