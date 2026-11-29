-- 4-station battery cell line data schema
PRAGMA foreign_keys = ON;
CREATE TABLE stations (
    station_id   TEXT PRIMARY KEY,      
    station_name TEXT NOT NULL,
    sequence_no  INTEGER NOT NULL      
);
CREATE TABLE equipment (
    equipment_id    TEXT PRIMARY KEY,
    station_id      TEXT NOT NULL REFERENCES stations(station_id),
    ideal_cycle_min REAL NOT NULL      
);
CREATE TABLE lots (
    lot_id       TEXT PRIMARY KEY,
    release_ts   TEXT NOT NULL,
    qty_start    INTEGER NOT NULL,
    qty_good     INTEGER,
    completed_ts TEXT
);
-- queued_ts = lot arrived at station, track_in_ts = processing started, track_out_ts = finished.
CREATE TABLE lot_events (
    event_id     INTEGER PRIMARY KEY,
    lot_id       TEXT NOT NULL REFERENCES lots(lot_id),
    station_id   TEXT NOT NULL REFERENCES stations(station_id),
    equipment_id TEXT NOT NULL REFERENCES equipment(equipment_id),
    queued_ts    TEXT NOT NULL,
    track_in_ts  TEXT NOT NULL,
    track_out_ts TEXT NOT NULL,
    qty_in       INTEGER NOT NULL,
    qty_out      INTEGER NOT NULL
);
CREATE TABLE equipment_states (
    state_id     INTEGER PRIMARY KEY,
    equipment_id TEXT NOT NULL REFERENCES equipment(equipment_id),
    state        TEXT NOT NULL,
    reason_code  TEXT, 
    start_ts     TEXT NOT NULL,
    end_ts       TEXT NOT NULL,
    duration_min REAL NOT NULL
);
CREATE TABLE test_results (
    result_id    INTEGER PRIMARY KEY,
    lot_id       TEXT NOT NULL REFERENCES lots(lot_id),
    cell_seq     INTEGER NOT NULL,
    test_ts      TEXT NOT NULL,
    capacity_ah  REAL NOT NULL,
    ir_mohm      REAL NOT NULL, 
    result       TEXT NOT NULL 
);
CREATE TABLE defects (
    defect_id    INTEGER PRIMARY KEY,
    lot_id       TEXT NOT NULL REFERENCES lots(lot_id),
    station_id   TEXT NOT NULL REFERENCES stations(station_id),
    equipment_id TEXT NOT NULL REFERENCES equipment(equipment_id),
    defect_code  TEXT NOT NULL,
    qty          INTEGER NOT NULL,
    ts           TEXT NOT NULL
);
CREATE INDEX idx_events_lot       ON lot_events(lot_id);
CREATE INDEX idx_events_station   ON lot_events(station_id, track_in_ts);
CREATE INDEX idx_events_equipment ON lot_events(equipment_id);
CREATE INDEX idx_states_equipment ON equipment_states(equipment_id, start_ts);
CREATE INDEX idx_test_lot         ON test_results(lot_id);
CREATE INDEX idx_defects_lot      ON defects(lot_id);
