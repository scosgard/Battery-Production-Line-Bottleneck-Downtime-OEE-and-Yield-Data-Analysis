-- Finding a bottleneck station: Compare average queue time to cycle time per station.
SELECT
    s.sequence_no,
    e.station_id,
    COUNT(*)                                                          AS lots_processed,
    ROUND(AVG((julianday(e.track_in_ts)  - julianday(e.queued_ts))  * 1440), 1) AS avg_queue_min,
    ROUND(AVG((julianday(e.track_out_ts) - julianday(e.track_in_ts)) * 1440), 1) AS avg_cycle_min
FROM lot_events e
JOIN stations s ON s.station_id = e.station_id
GROUP BY s.sequence_no, e.station_id
ORDER BY s.sequence_no;
