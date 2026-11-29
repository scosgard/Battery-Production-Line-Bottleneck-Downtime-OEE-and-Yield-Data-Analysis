"""
simulate.py - builds mes.db: data from a simulated battery production line.
Run:  python simulate.py
This simulation was coded using AI, with the following purposefully placed issues in the production line.
  1. Formation is the bottleneck.
  2. FORM-03 is the underperformer.
  3. Mild downward drift in capacity over time.
"""
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

# ---------------- Config ----------------
SEED = 42
N_LOTS = 1500
LOT_SIZE = 100
HORIZON_DAYS = 56                    # lot releases spread over 8 weeks
T0 = datetime(2026, 1, 5)            # simulation start (a Monday)
DB_PATH = Path("mes.db")
SCHEMA_PATH = Path("schema.sql")

CAP_MEAN, CAP_SD, CAP_LSL = 2.93, 0.04, 2.80     # Ah
IR_MEAN, IR_SD, IR_USL = 38.0, 3.0, 48.0          # milliohm
CAP_DRIFT_TOTAL = -0.02                           # Ah drift across the run
BAD_MACHINE = "FORM-03"
BAD_MACHINE_CAP_OFFSET = -0.05

STATIONS = [("ASM", "Assembly", 1), ("FORM", "Formation", 2),
            ("AGE", "Aging", 3), ("TEST", "Final Test", 4)]

# (equipment_id, station, ideal_cycle_min per lot, MTBF hours, mean downtime min)
EQUIPMENT = [
    ("ASM-01", "ASM", 45, 60, 30), ("ASM-02", "ASM", 45, 60, 30),
    ("FORM-01", "FORM", 135, 50, 45), ("FORM-02", "FORM", 135, 50, 45),
    ("FORM-03", "FORM", 135, 18, 60),     # <- underperformer
    ("AGE-01", "AGE", 120, 120, 30), ("AGE-02", "AGE", 120, 120, 30),
    ("AGE-03", "AGE", 120, 120, 30), ("AGE-04", "AGE", 120, 120, 30),
    ("TEST-01", "TEST", 25, 80, 20), ("TEST-02", "TEST", 25, 80, 20),
]

# Scrap rate per station and how scrap splits across defect codes
SCRAP = {
    "ASM":  (0.015, {"WELD_DEFECT": 0.6, "MISALIGNMENT": 0.4}),
    "FORM": (0.010, {"ELECTROLYTE_LEAK": 0.5, "FORMATION_FAULT": 0.5}),
    "AGE":  (0.008, {"HIGH_SELF_DISCHARGE": 1.0}),
}

DOWN_REASONS = {"JAM": .30, "SENSOR_FAULT": .25, "MATERIAL_SHORTAGE": .25, "PLC_ERROR": .20}
BAD_DOWN_REASONS = {"CHANNEL_FAULT": .60, "SENSOR_FAULT": .20, "PLC_ERROR": .20}

rng = np.random.default_rng(SEED)


def ts(minutes: float) -> str:
    return (T0 + timedelta(minutes=float(minutes))).strftime("%Y-%m-%d %H:%M:%S")


# ---------------- Downtime generation ----------------
def gen_downtime(eq_id, mtbf_h, mean_down, end_min):
    """Return sorted, non-overlapping [(start, end, reason, planned_flag)] in minutes."""
    events = []
    reasons = BAD_DOWN_REASONS if eq_id == BAD_MACHINE else DOWN_REASONS
    names, probs = list(reasons), list(reasons.values())
    t = 0.0
    while True:
        t += rng.exponential(mtbf_h * 60)
        if t > end_min:
            break
        dur = rng.lognormal(np.log(mean_down * 0.85), 0.6)
        events.append((t, t + dur, rng.choice(names, p=probs), 0))
        t += dur
    # weekly planned maintenance (2 h), staggered per machine
    offset = rng.uniform(0, 7 * 1440)
    k = 0
    while offset + k * 7 * 1440 < end_min:
        s = offset + k * 7 * 1440
        events.append((s, s + 120, "PLANNED_PM", 1))
        k += 1
    events.sort()
    resolved, prev_end = [], 0.0
    for s, e, r, p in events:            
        if s < prev_end:
            e, s = prev_end + (e - s), prev_end
        resolved.append((s, e, r, p))
        prev_end = e
    return resolved


def run_job(downs, ptr, t, dur):
    """Run a job of `dur` minutes starting no earlier than t, pausing across downtime.
    Returns (running_segments, finish_time, new_ptr)."""
    segs, rem = [], dur
    while True:
        while ptr < len(downs) and downs[ptr][1] <= t:
            ptr += 1
        if ptr < len(downs) and downs[ptr][0] <= t:
            t = downs[ptr][1]
            continue
        nxt = downs[ptr][0] if ptr < len(downs) else float("inf")
        if t + rem <= nxt:
            segs.append((t, t + rem))
            t += rem
            break
        segs.append((t, nxt))
        rem -= nxt - t
        t = nxt
    return segs, t, ptr


# ---------------- Simulation ----------------
def simulate():
    end_min = (HORIZON_DAYS + 14) * 1440
    mean_gap = HORIZON_DAYS * 1440 / N_LOTS
    release = np.cumsum(rng.exponential(mean_gap, N_LOTS))
    lot_ids = [f"LOT{i:05d}" for i in range(1, N_LOTS + 1)]

    equip = {e[0]: dict(station=e[1], ideal=e[2],
                        downs=gen_downtime(e[0], e[3], e[4], end_min),
                        free=0.0, ptr=0, segs=[]) for e in EQUIPMENT}

    qty = np.full(N_LOTS, LOT_SIZE)
    ready = release.copy()
    form_eq = {}
    events, defects, tests = [], [], []

    for st_id, _, _ in STATIONS:
        machines = [k for k, v in equip.items() if v["station"] == st_id]
        for i in np.argsort(ready):
            m = min(machines, key=lambda k: equip[k]["free"])
            eq = equip[m]
            dur = rng.lognormal(np.log(eq["ideal"]), 0.2)
            start_t = max(ready[i], eq["free"])
            segs, finish, eq["ptr"] = run_job(eq["downs"], eq["ptr"], start_t, dur)
            eq["free"] = finish
            eq["segs"] += segs
            track_in = segs[0][0]
            q_in = int(qty[i])

            if st_id in SCRAP:
                rate, codes = SCRAP[st_id]
                scrap = rng.binomial(q_in, rate)
                if scrap:
                    split = rng.multinomial(scrap, list(codes.values()))
                    for code, n in zip(codes, split):
                        if n:
                            defects.append((lot_ids[i], st_id, m, code, int(n), ts(finish)))
                q_out = q_in - scrap
            else:  # TEST: measure every remaining cell
                day_frac = min(track_in / (HORIZON_DAYS * 1440), 1.0)
                mu = CAP_MEAN + CAP_DRIFT_TOTAL * day_frac
                if form_eq[i] == BAD_MACHINE:
                    mu += BAD_MACHINE_CAP_OFFSET
                cap = rng.normal(mu, CAP_SD, q_in)
                ir = rng.normal(IR_MEAN, IR_SD, q_in)
                low_cap, high_ir = cap < CAP_LSL, ir > IR_USL
                fail = low_cap | high_ir
                t_str = ts(finish)
                for c in range(q_in):
                    tests.append((lot_ids[i], c + 1, t_str, round(float(cap[c]), 4),
                                  round(float(ir[c]), 2), "FAIL" if fail[c] else "PASS"))
                n_lc, n_hi = int(low_cap.sum()), int((high_ir & ~low_cap).sum())
                if n_lc:
                    defects.append((lot_ids[i], st_id, m, "LOW_CAPACITY", n_lc, t_str))
                if n_hi:
                    defects.append((lot_ids[i], st_id, m, "HIGH_IR", n_hi, t_str))
                q_out = q_in - int(fail.sum())

            if st_id == "FORM":
                form_eq[i] = m
            events.append((lot_ids[i], st_id, m, ts(ready[i]), ts(track_in), ts(finish), q_in, q_out))
            qty[i] = q_out
            ready[i] = finish

    global_end = max(e["free"] for e in equip.values())
    return release, lot_ids, qty, ready, equip, events, defects, tests, global_end


def build_states(equip, global_end):
    rows = []
    for m, eq in equip.items():
        timeline = [(s, e, "RUNNING", None) for s, e in eq["segs"]]
        for s, e, reason, planned in eq["downs"]:
            if s < global_end:
                timeline.append((s, min(e, global_end), "DOWN_PLANNED" if planned else "DOWN_UNPLANNED", reason))
        timeline.sort()
        cursor, full = 0.0, []
        for s, e, state, reason in timeline:
            if s > cursor:
                full.append((cursor, s, "IDLE", None))
            full.append((s, e, state, reason))
            cursor = max(cursor, e)
        if cursor < global_end:
            full.append((cursor, global_end, "IDLE", None))
        rows += [(m, st, rs, ts(s), ts(e), round(e - s, 2)) for s, e, st, rs in full]
    return rows


def write_db(release, lot_ids, qty, done, equip, events, defects, tests, global_end):
    DB_PATH.unlink(missing_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA_PATH.read_text())
    con.executemany("INSERT INTO stations VALUES (?,?,?)", STATIONS)
    con.executemany("INSERT INTO equipment VALUES (?,?,?)", [(e[0], e[1], e[2]) for e in EQUIPMENT])
    con.executemany("INSERT INTO lots VALUES (?,?,?,?,?)",
                    [(lot_ids[i], ts(release[i]), LOT_SIZE, int(qty[i]), ts(done[i])) for i in range(N_LOTS)])
    con.executemany("INSERT INTO lot_events (lot_id,station_id,equipment_id,queued_ts,track_in_ts,track_out_ts,qty_in,qty_out) VALUES (?,?,?,?,?,?,?,?)", events)
    con.executemany("INSERT INTO equipment_states (equipment_id,state,reason_code,start_ts,end_ts,duration_min) VALUES (?,?,?,?,?,?)", build_states(equip, global_end))
    con.executemany("INSERT INTO test_results (lot_id,cell_seq,test_ts,capacity_ah,ir_mohm,result) VALUES (?,?,?,?,?,?)", tests)
    con.executemany("INSERT INTO defects (lot_id,station_id,equipment_id,defect_code,qty,ts) VALUES (?,?,?,?,?,?)", defects)
    con.commit()
    return con


def sanity_check(con):
    print("\nRow counts:")
    for t in ["lots", "lot_events", "equipment_states", "test_results", "defects"]:
        print(f"  {t:18s}{con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>9,}")
    print("\nAvg queue vs cycle time (min) by station:")
    for r in con.execute("""
        SELECT station_id,
               ROUND(AVG((julianday(track_in_ts)-julianday(queued_ts))*1440),1),
               ROUND(AVG((julianday(track_out_ts)-julianday(track_in_ts))*1440),1)
        FROM lot_events GROUP BY station_id ORDER BY MIN(event_id)"""):
        print("  %-5s queue=%8.1f  cycle=%7.1f" % r)
    print("\nFinal-test fail rate by formation machine:")
    for r in con.execute("""
        SELECT f.equipment_id, ROUND(100.0*SUM(t.result='FAIL')/COUNT(*),2)
        FROM test_results t JOIN lot_events f ON f.lot_id=t.lot_id AND f.station_id='FORM'
        GROUP BY f.equipment_id"""):
        print("  %-8s %5.2f%% fail" % r)


if __name__ == "__main__":
    out = simulate()
    con = write_db(*out)
    sanity_check(con)
    con.close()
    print(f"\nWrote {DB_PATH.resolve()}")
