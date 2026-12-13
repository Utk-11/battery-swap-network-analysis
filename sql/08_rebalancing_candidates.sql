-- 08. Rebalancing: quiet stations holding many batteries, and the stations
--     losing the most swaps. Moving batteries from the first to the second
--     costs nothing and serves more drivers.
WITH params AS (
    SELECT (SELECT value FROM assumptions WHERE name = 'open_hours')
         / (SELECT value FROM assumptions WHERE name = 'charge_hours') AS swaps_per_battery
),
per_station AS (
    SELECT s.station_id, s.zone, s.batteries,
           100.0 * SUM(CASE WHEN w.status = 'completed' THEN 1 ELSE 0 END)
                 / COUNT(DISTINCT substr(w.requested_at, 1, 10))
                 / (s.batteries * p.swaps_per_battery)                 AS utilisation_pct,
           SUM(CASE WHEN w.status = 'stockout' THEN 1 ELSE 0 END)      AS stockouts
    FROM stations s
    JOIN swaps w ON w.station_id = s.station_id
    CROSS JOIN params p
    GROUP BY s.station_id, s.zone, s.batteries
),
tagged AS (
    SELECT *,
           RANK() OVER (ORDER BY stockouts DESC) AS stockout_rank,
           CASE WHEN utilisation_pct < 45 AND batteries >= 24 THEN 'give batteries'
                WHEN RANK() OVER (ORDER BY stockouts DESC) <= 5 THEN 'receive batteries'
           END AS suggestion
    FROM per_station
)
SELECT suggestion, station_id, zone, batteries,
       ROUND(utilisation_pct, 1) AS utilisation_pct, stockouts
FROM tagged
WHERE suggestion IS NOT NULL
ORDER BY suggestion, stockouts DESC;
