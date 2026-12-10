# Alternating-Order Performance Validation

Paired benchmark runs: 6.
Each invocation includes three trials per workload.
One warm-up invocation per implementation is excluded.

| Workload | Before events/s | After events/s | Median paired speedup | Observed speedup range |
|---|---:|---:|---:|---:|
| fresh | 2,250,511 | 3,657,562 | 1.66x | 1.29–1.87x |
| moderate_history | 2,541,540 | 3,956,474 | 1.60x | 1.42–1.79x |
| large_history | 2,546,305 | 4,145,622 | 1.59x | 1.53–1.85x |
| deep_book | 24,722 | 56,189 | 2.32x | 2.11–2.47x |

## Methodology and limitations

Both revisions use the unchanged benchmark source.
Execution order alternates between paired runs.
Statistics within each invocation are trial medians.
Speedups are ratios calculated within each pair.
Reported ranges are observed ranges, not confidence intervals.

Measurements are synthetic timed event-step rates,
not end-to-end exchange throughput.
System load and thermal conditions remain uncontrolled.
Independent hardware replication remains future work.

The CSV retains per-trial summaries, not individual
event-level latency samples.
