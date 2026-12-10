# ADR 0001: Deterministic discrete-event simulation

Status: Accepted as initial design direction

## Context

Reproducible failure discovery requires the ability to compare
market trajectories from equivalent starting conditions.

Wall-clock scheduling and uncontrolled randomness can obscure
whether outcomes differ because of an intervention or because
of unrelated execution variation.

## Decision

Use a deterministic discrete-event runtime with an explicit
logical clock, stable event ordering, seeded random streams,
and complete state snapshots.

Keep each individual market simulation sequential initially.
Parallelize independent simulation experiments instead.

## Alternatives considered

### Wall-clock simulation

Useful for real-time integration but introduces scheduling
variation and complicates controlled experimental comparisons.

### Concurrent execution inside each market

Potential throughput improvements but introduces synchronization
complexity and ordering ambiguity.

### Fixed time-step simulation

Simpler scheduling but can lose event ordering precision
or require inefficient empty time steps.

## Consequences

- Reproducible failures become testable engineering artifacts.
- Snapshot completeness becomes a correctness requirement.
- Simulation determinism must be verified by automated tests.
- Event ordering and random streams require explicit contracts.
- Single-market execution may initially limit throughput.
- Cross-platform bitwise determinism remains outside the
  initial guarantee.

## Acceptance criteria

- Identical supported inputs reproduce identical event histories.
- Restoring a snapshot reproduces its continuation.
- Independent branches cannot mutate each other's state.
- Event ordering and financial accounting invariants hold.
