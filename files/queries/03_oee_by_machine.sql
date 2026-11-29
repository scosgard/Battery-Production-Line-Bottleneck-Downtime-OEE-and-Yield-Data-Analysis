-- BUSINESS QUESTION: How effectively is each machine running?
-- OEE = Availability x Performance x Quality
--   Availability = 1 - unplanned downtime / (total time - planned downtime)
--                  (idle time is NOT a loss here: it means no lots were waiting)
--   Performance  = (lots processed x ideal cycle time) / actual running time
--   Quality      = cells out / cells in at that machine's station
WITH time_by_state AS (
    SELECT equipment_id,
           SUM(CASE WHEN state = 'RUNNING'        THEN duration_min ELSE 0 END) AS run_min,
           SUM(CASE WHEN state = 'DOWN_UNPLANNED' THEN duration_min ELSE 0 END) AS unplanned_min,
           SUM(CASE WHEN state = 'DOWN_PLANNED'   THEN duration_min ELSE 0 END) AS planned_min,
           SUM(duration_min)                                                    AS total_min
    FROM equipment_states
    GROUP BY equipment_id
),
output AS (
    SELECT equipment_id,
           COUNT(*)      AS lots,
           SUM(qty_in)   AS cells_in,
           SUM(qty_out)  AS cells_out
    FROM lot_events
    GROUP BY equipment_id
),
oee AS (
    SELECT eq.station_id,
           eq.equipment_id,
           1.0 - t.unplanned_min / (t.total_min - t.planned_min)  AS availability,
           MIN(1.0, o.lots * eq.ideal_cycle_min / t.run_min)      AS performance,
           1.0 * o.cells_out / o.cells_in                         AS quality,
           t.run_min / (t.total_min - t.planned_min)              AS utilization
    FROM equipment eq
    JOIN time_by_state t USING (equipment_id)
    JOIN output o        USING (equipment_id)
)
SELECT station_id,
       equipment_id,
       ROUND(100 * availability, 1)                          AS availability_pct,
       ROUND(100 * performance, 1)                           AS performance_pct,
       ROUND(100 * quality, 1)                               AS quality_pct,
       ROUND(100 * availability * performance * quality, 1)  AS oee_pct,
       ROUND(100 * utilization, 1)                           AS utilization_pct
FROM oee
ORDER BY station_id, equipment_id;
