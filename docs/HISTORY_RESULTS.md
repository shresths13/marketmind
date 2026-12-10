# Transaction History Optimization Results

Median statistics across three trials per workload.

| Workload | Baseline events/s | Optimized events/s | Speedup | Baseline p99 (us) | Optimized p99 (us) |
|---|---:|---:|---:|---:|---:|
| fresh | 301,284 | 777,711 | 2.58x | 5.83 | 2.50 |
| moderate_history | 40,013 | 1,222,167 | 30.54x | 27.79 | 1.08 |
| large_history | 10,292 | 1,830,245 | 177.84x | 109.67 | 0.75 |
| deep_book | 7,151 | 28,535 | 3.99x | 148.33 | 99.42 |

## Checkpoint latency

| Workload | Metric | Baseline p50 (us) | Optimized p50 (us) |
|---|---|---:|---:|
| fresh | checkpoint_capture | 0.92 | 2.33 |
| fresh | checkpoint_restore | 2.92 | 13.75 |
| moderate_history | checkpoint_capture | 3.92 | 10.04 |
| moderate_history | checkpoint_restore | 12.67 | 30.12 |
| large_history | checkpoint_capture | 17.88 | 28.33 |
| large_history | checkpoint_restore | 44.25 | 75.33 |
| deep_book | checkpoint_capture | 32.12 | 28.46 |
| deep_book | checkpoint_restore | 65.29 | 71.46 |

Measurements use sequential before-and-after runs on the
same machine and unchanged synthetic benchmark workloads.

Timed operations per second excludes scheduling, output,
networking, and external data ingestion.

These are preliminary local results, not independent
production benchmarks. System load and thermal variation
were not experimentally controlled.

Per-trial summary measurements and environment metadata
are retained in benchmarks/results/.
