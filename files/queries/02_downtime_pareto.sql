-- Which downtime reasons cost the most hours, and which machines are at fault?
WITH reason_totals AS (
    SELECT reason_code,
           COUNT(*)                       AS events,
           ROUND(SUM(duration_min) / 60.0, 1) AS down_hours
    FROM equipment_states
    WHERE state = 'DOWN_UNPLANNED'
    GROUP BY reason_code
)
SELECT reason_code,
       events,
       down_hours,
       ROUND(100.0 * down_hours / SUM(down_hours) OVER (), 1) AS pct_of_total,
       ROUND(100.0 * SUM(down_hours) OVER (ORDER BY down_hours DESC
                                           ROWS UNBOUNDED PRECEDING)
                   / SUM(down_hours) OVER (), 1)              AS cumulative_pct
FROM reason_totals
ORDER BY down_hours DESC;

-- Which machines lose the most time?
SELECT equipment_id,
       COUNT(*)                                   AS events,
       ROUND(SUM(duration_min) / 60.0, 1)         AS down_hours,
       ROUND(AVG(duration_min), 1)                AS avg_min_per_event,
       ROUND(100.0 * SUM(duration_min) / SUM(SUM(duration_min)) OVER (), 1) AS pct_of_line_downtime
FROM equipment_states
WHERE state = 'DOWN_UNPLANNED'
GROUP BY equipment_id
ORDER BY down_hours DESC;
