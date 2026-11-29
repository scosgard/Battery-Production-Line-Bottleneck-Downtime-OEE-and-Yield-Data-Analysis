# Battery Production Line Data Analysis: Bottleneck, Downtime, OEE and Yield

A SQL-based analysis of a simulated battery cell production line. turning lot tracking, equipment state, and test data into answers about throughput, downtime, and yield.

# Repository structure

```
├── simulate.py
├── schema.sql
├── mes.db                 
├── queries/
│   ├── 01_cycle_vs_queue.sql
│   ├── 02_downtime_pareto.sql
│   ├── 03_oee_by_machine.sql
│   └── 04_test_failures_by_formation_machine.sql     
└── analysis.ipynb 
```

## How to run

```bash
pip install -r requirements.txt
python simulate.py
jupyter notebook analysis.ipynb
```

This uses a fixed random seed, results are repoducible.


| Table | What it holds |
|---|---|
| `stations`, `equipment` | Line layout: 4 stations, 11 machines, ideal cycle time per machine |
| `lots` | One row per lot of 100 cells |
| `lot_events` | Queued, track-in, and track-out times per lot per station (the core MES transaction data) |
| `equipment_states` | Continuous running / idle / planned-down / unplanned-down timeline for every machine |
| `test_results` | Per-cell capacity and internal resistance at final test |
| `defects` | Scrap records by station and defect code |

## How the data was simulated

Real production data is proprietary, so I used AI to make a realistic simulation(simulate.py).

- Cycle times follow lognormal distributions, as real process times are right-skewed.
- Machine breakdowns arrive at random intervals (exponential) with lognormal repair times, plus weekly planned maintenance.
- Lots queue first-in-first-out at each station and are assigned to the first available machine. Jobs pause when a machine goes down.
- All data is simulated. The patterns found were planted, so this demonstrates analytical method, not real-world discovery.
- OEE quality only captures scrap at a machine's own station. FORM-03's bad cells fail later at final test, so station-level OEE understates its true quality loss. Section 4 of the notebook addresses this with a downstream trace.
- The impact estimate assumes Formation is the bottleneck, so lost machine hours translate directly into lost line output.
- Cell-to-cell variation is assumed, not measured.

