-- 09. One row per station per day: the table the Excel dashboard is built on.
SELECT substr(w.requested_at, 1, 10)                                     AS date,
       substr(w.requested_at, 1, 7)                                      AS month,
       w.station_id, s.zone, s.area_type, s.batteries,
       COUNT(*)                                                          AS requests,
       SUM(CASE WHEN w.status = 'completed' THEN 1 ELSE 0 END)           AS completed,
       SUM(CASE WHEN w.status = 'stockout'  THEN 1 ELSE 0 END)           AS stockouts,
       SUM(CASE WHEN w.status = 'completed' AND w.vehicle_type = 'e-rickshaw'  THEN 1 ELSE 0 END) AS completed_3w,
       SUM(CASE WHEN w.status = 'completed' AND w.vehicle_type = '2W delivery' THEN 1 ELSE 0 END) AS completed_2w,
       SUM(CASE WHEN w.status = 'completed' THEN w.price_rs ELSE 0 END)  AS revenue_rs,
       SUM(CASE WHEN w.status = 'stockout'  THEN w.price_rs ELSE 0 END)  AS lost_revenue_rs
FROM swaps w
JOIN stations s ON s.station_id = w.station_id
GROUP BY date, month, w.station_id, s.zone, s.area_type, s.batteries
ORDER BY date, w.station_id;
