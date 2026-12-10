# Event-Driven Simulation

## Runtime contract

The simulator owns the market and event scheduler.

Initial agent funding is configured before the first
processed event. Actions are scheduled using logical
timestamps and deterministic sequence numbers.

Each step processes one event and returns its key,
payload, outcome, and resulting trades.

Expected order rejections consume their scheduled event
without changing market state.

Unexpected exceptions propagate rather than being
silently converted into ordinary agent failures.

## Current limitations

Order validation exceptions are currently mapped to
coarse outcome categories. Typed domain errors should
replace generic exception classification before release.

Only sequential, zero-fee, limit-order execution is
supported.

Repeated trace tests establish reproducibility for the
tested deterministic workloads, not general replay
correctness for arbitrary stochastic policies.

Complete checkpoints, persistent event logs, independent
random streams, and external data integration are future
milestones.
