-- 02. Station utilisation: swaps served per day against what the station's
--     batteries could serve. One battery can serve open_hours / charge_hours
--     swaps a day (17 / 2 = 8.5).
WITH params AS (
    SELECT (SELECT value FROM assumptions WHERE name = 'open_hours')
         / (SELECT value FROM assumptions WHERE name = 'charge_hours') AS swaps_per_battery
),
per_station AS (
    SELECT s.station_id, s.zone, s.area_type, s.batteries,
           COUNT(DISTINCT substr(w.requested_at, 1, 10))                AS days_open,
           COUNT(*)                                                     AS requests,
           SUM(CASE WHEN w.status = 'completed' THEN 1 ELSE 0 END)      AS completed,
           SUM(CASE WHEN w.status = 'stockout'  THEN 1 ELSE 0 END)      AS stockouts
    FROM stations s
    JOIN swaps w ON w.station_id = s.station_id
    GROUP BY s.station_id, s.zone, s.area_type, s.batteries
)
SELECT station_id, zone, area_type, batteries,
       ROUND(1.0 * completed / days_open, 1)                                   AS swaps_per_day,
       ROUND(batteries * p.swaps_per_battery, 0)                               AS capacity_per_day,
       ROUND(100.0 * completed / days_open / (batteries * p.swaps_per_battery), 1) AS utilisation_pct,
       ROUND(100.0 * stockouts / requests, 1)                                  AS stockout_pct,
       RANK() OVER (ORDER BY 1.0 * completed / days_open / batteries DESC)     AS busiest_rank
FROM per_station
CROSS JOIN params p
ORDER BY busiest_rank;
