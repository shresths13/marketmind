# Alternating-Order Performance Validation

Paired benchmark runs: 6.
Each invocation includes three trials per workload.
One warm-up invocation per implementation is excluded.

| Workload | Before events/s | After events/s | Median paired speedup | Observed speedup range |
|---|---:|---:|---:|---:|
| fresh | 288,994 | 2,577,897 | 8.85x | 7.74–9.31x |
| moderate_history | 35,331 | 2,770,443 | 76.36x | 72.98–84.01x |
| large_history | 9,531 | 2,911,050 | 300.72x | 262.21–315.78x |
| deep_book | 6,422 | 28,798 | 4.47x | 4.25–4.63x |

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

## Sanitizer validation

All registered CTest targets passed under AddressSanitizer and UndefinedBehaviorSanitizer on the tested machine.
Leak detection was disabled for macOS compatibility.
Passing tests do not prove the absence of all memory defects.
