# Simulation Checkpoints

## Captured state

A checkpoint contains:

- Canonically ordered exchange state and historical order IDs.
- Agent accounts, funding totals, and collected fees.
- Outstanding order reservations and ownership.
- Pending event queue.
- Last processed event key and next sequence number.
- Simulation initialization status.

Checkpoints expose no public mutation interface.

## Restoration

Restore the exchange from logical data and reconstruct
its iterator-based cancellation index.

Copy the ledger, reservation book, and scheduler into
independently owned simulation state.

Restoration must not depend on the original object's lifetime.

## Counterfactual execution

Capture a checkpoint, restore independent branches,
and schedule controlled interventions in selected branches.

An unchanged branch must reproduce the original continuation
under equivalent subsequent inputs.

The initial intervention test removes a resting sell order
before an incoming buy order, producing a different execution
and reservation outcome.

## Limitations

Checkpoints currently exist only in memory.

Persistent serialization, schema migration, integrity hashes,
random generator states, policy states, and external data cursors
remain future work.

The simulator currently has no stochastic policy state to capture.

Checkpoint costs grow with exchange history, account count,
outstanding reservations, and pending event count.

Performance and memory costs must be measured before introducing
large-scale branching workloads.
