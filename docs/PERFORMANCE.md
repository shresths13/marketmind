# MarketMind Performance Methodology

## Purpose

Measure the correctness-first transactional implementation
before introducing performance optimizations.

## Workloads

| Workload | Prior processed IDs | Initial resting orders |
| --- | ---: | ---: |
| Fresh | 0 | 0 |
| Moderate history | 1024 | 0 |
| Large history | 4096 | 0 |
| Deep book | 4096 | 512 |

Each workload executes three independent trials.

Each trial includes 256 measured order events, consisting
of 128 alternating buyer-seller trades.

The resting buy orders in the deep-book workload do not
cross the benchmark execution price.

Order history increases throughout the measured workload.

## Metrics

- Mean execution latency.
- Median, p95 and p99 latency.
- Timed operations per second.
- Checkpoint capture latency.
- Checkpoint restoration latency.

Latency uses a monotonic steady clock.

Percentiles use the nearest-rank method.

Timed operations per second is the number of operations
divided by the sum of their individually measured durations.
It is not end-to-end system throughput.

## Measurement boundaries

Event scheduling, initial workload construction, result
validation, output, and networking are outside event timing.

Checkpoint destruction is outside checkpoint timing.

Checkpoint samples are taken after the measured order workload,
with one pending event.

Each trial validates trade results, account balances,
reservations, financial conservation and checkpoint independence.

## Reproduction

    cmake -S . -B build/release -G Ninja \
        -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON

    cmake --build build/release --parallel 4

    ctest --test-dir build/release --output-on-failure

    ./build/release/market_benchmark

## Limitations

Single-threaded synthetic in-memory workloads.
No network, persistence, ML inference or live exchange traffic.

This benchmark measures the current full-state staging approach,
not the standalone upstream HFT matching engine.

Three trials provide preliminary baseline measurements,
not comprehensive performance characterization.

Small checkpoint sample counts limit tail-latency inference.

Results depend on hardware, compiler, system load, allocator
behavior and thermal conditions.

No empirical performance claims are made until measurements
have been collected and reviewed.
