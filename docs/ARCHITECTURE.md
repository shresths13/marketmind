# MarketMind System Architecture

Status: Proposed
Initial implementation: CPU-first, single-asset simulation

## 1. System layers

| Layer | Responsibility |
| --- | --- |
| Exchange | Order matching, cancellation, market depth |
| Runtime | Logical clock, event scheduling, deterministic execution |
| Accounting | Cash, inventory, fees, portfolio valuation |
| Agents | Observations, actions, policy state |
| Snapshot | State capture, restoration, canonical serialization |
| Counterfactual | Controlled interventions and trajectory branching |
| Adversarial | Constrained search for policy failures |
| Research | Statistical evaluation, baselines, experiment manifests |
| Infrastructure | Parallel execution, persistence, API, visualization |

## 2. Dependency boundaries

The exchange must not depend on ML frameworks, visualization,
databases, or network services.

The runtime owns scheduling and authoritative simulation state.

Policies receive observations and return actions through explicit
interfaces. They cannot directly mutate exchange state.

Research modules operate through the simulation interface rather
than modifying exchange internals.

Python orchestrates experiments and machine learning.
C++ handles the matching engine and performance-critical runtime.

Language boundaries will be introduced only where benchmarks
or implementation requirements justify them.

## 3. Deterministic execution

Use integer logical timestamps instead of wall-clock time.

Events have a stable ordering key:

    (logical_timestamp, priority, sequence_number)

Sequence numbers resolve ties independently of container ordering
and operating system scheduling.

Use integer price ticks and asset quantities. Monetary accounting
uses explicitly defined integer units and checked arithmetic.

Do not depend on unordered container iteration for execution order.

Randomness must be explicit, seeded, and captured as simulator state.

Separate random streams by agent and exogenous market process.
Streams should use stable identifiers rather than process-specific
hash values.

Deterministic replay is initially guaranteed only within a verified
simulator version and supported execution configuration.

## 4. Snapshot contract

A complete snapshot must preserve:

- Logical clock and next event sequence number.
- Resting orders, queue priority, and exchange state.
- Agent cash, inventory, and outstanding orders.
- Pending events and scheduler state.
- Relevant policy and observation history.
- Random generator states and stream identifiers.
- Market configuration and intervention state.

A snapshot must be independent of process memory addresses.

Restored snapshots must not share mutable state with the original.

Canonical serialization must use documented field ordering,
numeric representations, and schema versions.

## 5. Counterfactual execution

1. Initialize the simulator using a recorded configuration.
2. Run until the specified branching event.
3. Capture a complete immutable snapshot.
4. Restore an independent baseline branch.
5. Restore an independent intervention branch.
6. Apply the specified intervention to the latter.
7. Run both branches under controlled experimental conditions.
8. Record outcomes, differences, and experiment provenance.

Shared exogenous randomness should be preserved where meaningful.
Endogenous actions may legitimately diverge between branches.

Intervention results describe the simulated environment.
They do not establish causal effects in real financial markets.

## 6. Financial correctness

All executions require explicit buyer and seller identities.

Track fees and external cash or asset flows separately.

Reconcile aggregate cash and inventory against initial balances
and recorded external flows.

Mark-to-market valuation must define a fallback for unavailable
or one-sided market prices.

Reject invalid orders explicitly and document margin, short-selling,
and insufficient-balance behavior before implementing them.

## 7. Experiment provenance

Each experiment records:

- Simulator version and Git commit.
- Configuration and schema versions.
- Policy identity and checkpoint digest.
- Seed and random stream configuration.
- Intervention parameters.
- Evaluation budget and stopping conditions.
- Runtime environment and dependency versions.
- Result artifacts and relevant integrity digests.

## 8. Parallel execution

Parallelize independent experiment runs before attempting
concurrent execution inside a single simulated market.

Workers must not share mutable market state.

Measure scaling, memory consumption, and scheduling overhead
before introducing distributed infrastructure.

## 9. Validation strategy

- Unit tests for individual components.
- Invariant and property-based tests.
- Snapshot round-trip tests.
- Deterministic event-log comparisons.
- Branch isolation tests.
- Accounting reconciliation tests.
- Regression fixtures for discovered policy failures.
- Performance benchmarks with documented workloads.

## 10. Implementation sequence

1. Audit and integrate the existing matching engine.
2. Define event and accounting models.
3. Implement the deterministic scheduler.
4. Connect execution and portfolio accounting.
5. Implement snapshot restoration and replay.
6. Introduce controlled interventions.
7. Add baseline and reinforcement learning policies.
8. Build adversarial search and statistical evaluation.
9. Add parallel experiments and research interfaces.

Infrastructure must support the research contribution,
not substitute for it.
