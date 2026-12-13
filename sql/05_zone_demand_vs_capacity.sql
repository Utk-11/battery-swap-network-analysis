-- 05. Which zones need more capacity? September demand per day against the
--     capacity of the stations open in each zone (new stations count only for
--     the days they were open).
WITH params AS (
    SELECT (SELECT value FROM assumptions WHERE name = 'open_hours')
         / (SELECT value FROM assumptions WHERE name = 'charge_hours') AS swaps_per_battery
),
demand AS (
    SELECT st.zone,
           COUNT(*) / 30.0                                               AS requests_per_day,
           SUM(CASE WHEN w.status = 'stockout' THEN 1 ELSE 0 END) / 30.0 AS stockouts_per_day
    FROM swaps w
    JOIN stations st ON st.station_id = w.station_id
    WHERE w.requested_at >= '2026-09-01'
    GROUP BY st.zone
),
supply AS (
    SELECT st.zone,
           COUNT(*) AS stations,
           SUM(st.batteries * p.swaps_per_battery
               * (julianday('2026-10-01') - julianday(MAX(st.open_date, '2026-09-01'))) / 30.0)
                    AS capacity_per_day
    FROM stations st
    CROSS JOIN params p
    WHERE st.open_date < '2026-10-01'
    GROUP BY st.zone
)
SELECT d.zone, s.stations,
       ROUND(d.requests_per_day, 0)                               AS requests_per_day,
       ROUND(s.capacity_per_day, 0)                               AS capacity_per_day,
       ROUND(100 * d.requests_per_day / s.capacity_per_day, 1)    AS demand_vs_capacity_pct,
       ROUND(d.stockouts_per_day, 1)                              AS stockouts_per_day
FROM demand d
JOIN supply s ON s.zone = d.zone
ORDER BY demand_vs_capacity_pct DESC;
