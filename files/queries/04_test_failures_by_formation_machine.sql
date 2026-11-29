-- BUSINESS QUESTION: Do final-test failures trace back to a specific Formation machine?
-- (Lightweight lot genealogy: join each tested cell to the machine its lot used at Formation.)
WITH lot_form AS (
    SELECT lot_id, equipment_id AS form_machine
    FROM lot_events
    WHERE station_id = 'FORM'
),
by_machine AS (
    SELECT lf.form_machine,
           COUNT(*)                                       AS cells_tested,
           SUM(t.result = 'FAIL')                         AS cells_failed,
           SUM(t.capacity_ah < 2.80)                      AS low_capacity,
           ROUND(AVG(t.capacity_ah), 4)                   AS avg_capacity_ah
    FROM test_results t
    JOIN lot_form lf USING (lot_id)
    GROUP BY lf.form_machine
)
SELECT form_machine,
       cells_tested,
       cells_failed,
       ROUND(100.0 * cells_failed / cells_tested, 2)      AS fail_rate_pct,
       avg_capacity_ah,
       ROUND(100.0 * cells_failed / cells_tested
             / (100.0 * SUM(cells_failed) OVER () / SUM(cells_tested) OVER ()), 1)
                                                          AS vs_line_average_x
FROM by_machine
ORDER BY fail_rate_pct DESC;
SELECT strftime('%Y-W%W', t.test_ts)                      AS week,
       ROUND(100.0 * SUM(t.result='FAIL' AND lf.equipment_id = 'FORM-03')
             / NULLIF(SUM(lf.equipment_id = 'FORM-03'), 0), 2)  AS form03_fail_pct,
       ROUND(100.0 * SUM(t.result='FAIL' AND lf.equipment_id <> 'FORM-03')
             / NULLIF(SUM(lf.equipment_id <> 'FORM-03'), 0), 2) AS other_forms_fail_pct
FROM test_results t
JOIN lot_events lf ON lf.lot_id = t.lot_id AND lf.station_id = 'FORM'
GROUP BY week
ORDER BY week;
