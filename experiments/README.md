# Experiments

One page per experiment: what it asks, how it runs (the exact command), and where its results
are. IDs are `X<layer>.<n>`; layers: 0 measurement, 1 t-route cost, 2 t-route scaling,
3 correctness, 4 operational fit, 5 pipeline around t-route.

Every number carries a tag `[V · W · D · H · K]`: variant, workload (case), domain (VPU),
host, knobs. V1 = `baseline-long`; H2 = the benchmark VM (AMD EPYC 7532, 24 vCPU, 119 GiB).
A timing counts only if its batch passes the health checks, including agreement with the
NWM's own flow ("vs NWM" in `summary.md`).

| ID | Experiment | Status | Result |
|---|---|---|---|
| [X0.1](X0.1.md) | Run-to-run noise: ana-1d × 3 | planned | |
| [X1.1](X1.1.md) | t-route cost, chained AnA, 30 days | planned | |
| [X1.2](X1.2.md) | t-route cost, retro v3.0, 30 days | planned | |
| [X1.3](X1.3.md) | t-route cost, chained AnA, water year 2022 | planned | |
| [X1.4](X1.4.md) | t-route cost, retro v3.0, water year 2022 | planned | |
| [X1.7](X1.7.md) | CONUS, water year 2022, chained AnA, all fixes | done | 5.95 h per simulated year, 8 cores, one run |

Page format: Question · Design (tag, what changes, what is fixed) · Command · Result (batch
folder, headline numbers from its `summary.md` / `cost.csv`) · Notes.
