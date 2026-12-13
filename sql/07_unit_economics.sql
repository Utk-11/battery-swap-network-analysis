-- 07. Station unit economics for September: revenue minus the cost of
--     electricity, rent, staff and batteries. Only stations open all month.
WITH a AS (
    SELECT
        (SELECT value FROM assumptions WHERE name = 'energy_cost_erickshaw') AS energy_3w,
        (SELECT value FROM assumptions WHERE name = 'energy_cost_2w')        AS energy_2w,
        (SELECT value FROM assumptions WHERE name = 'staff_cost_month')      AS staff,
        (SELECT value FROM assumptions WHERE name = 'battery_cost_month')    AS per_battery
),
sep AS (
    SELECT station_id,
           SUM(CASE WHEN status = 'completed' THEN price_rs ELSE 0 END)                            AS revenue,
           SUM(CASE WHEN status = 'completed' AND vehicle_type = 'e-rickshaw'  THEN 1 ELSE 0 END)  AS swaps_3w,
           SUM(CASE WHEN status = 'completed' AND vehicle_type = '2W delivery' THEN 1 ELSE 0 END)  AS swaps_2w
    FROM swaps
    WHERE requested_at >= '2026-09-01'
    GROUP BY station_id
),
pnl AS (
    SELECT s.station_id, s.zone, s.area_type, s.batteries,
           sep.revenue,
           sep.swaps_3w * a.energy_3w + sep.swaps_2w * a.energy_2w   AS energy,
           s.monthly_rent                                            AS rent,
           a.staff                                                   AS staff,
           s.batteries * a.per_battery                               AS battery_cost,
           sep.swaps_3w + sep.swaps_2w                               AS swaps
    FROM stations s
    JOIN sep ON sep.station_id = s.station_id
    CROSS JOIN a
    WHERE s.open_date <= '2026-09-01'
)
SELECT station_id, zone, area_type, batteries,
       revenue                                                   AS revenue_rs,
       ROUND(energy + rent + staff + battery_cost, 0)            AS total_cost_rs,
       ROUND(revenue - energy - rent - staff - battery_cost, 0)  AS contribution_rs,
       ROUND(100.0 * (revenue - energy - rent - staff - battery_cost) / revenue, 1) AS margin_pct,
       ROUND((rent + staff + battery_cost) / ((revenue - energy) / swaps) / 30.0, 0)
                                                                 AS breakeven_swaps_per_day,
       ROUND(swaps / 30.0, 0)                                    AS actual_swaps_per_day
FROM pnl
ORDER BY contribution_rs;
