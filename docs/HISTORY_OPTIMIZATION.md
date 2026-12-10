# Incremental Transaction History

## Baseline problem

The reference market stages a complete exchange snapshot
for every transaction.

This sorts historical order identifiers and reconstructs
historical membership even when only one identifier changes.

## Optimization

The authoritative exchange retains its historical ID set.

A private transaction clone reconstructs only active orders
and their cancellation indices.

Before staging a submission, the market checks the original
history for duplicate order identifiers.

All matching, settlement, reservation changes, and validation
occur on independent staged state.

After successful validation, insert the accepted identifier
into the authoritative history and transfer that history to
the staged exchange using a non-throwing swap.

Publish the staged market using a non-throwing pointer swap.

Cancellation transfers history without inserting a new ID.

## Correctness boundary

The temporary active-state clone is intentionally incomplete.

It must not escape the private market transaction boundary
or be used as a complete simulation checkpoint.

Allocation failure during history insertion leaves the
original history unchanged under the default hash behavior.

After successful insertion, the remaining publication
operations are non-throwing.

Rejected submissions do not consume historical IDs.

## Complexity

Ordinary historical membership checks and insertions have
expected amortized constant-time complexity.

Hash table rehashing can occasionally require linear work.

Active orders, accounts, and reservations are still copied.

Complete checkpoints retain the original full history
capture and reconstruction behavior.

## Limitations

This optimization does not establish production HFT latency.

The simulator still performs full active-state staging.

Persistent history, crash recovery, concurrent market
execution, and incremental order-book undo logs are not
implemented.

## Validation

Existing settlement, cancellation, rollback, and checkpoint
tests must continue to pass.

Additional regression tests exercise completed order IDs,
active order IDs, repeated history transfers, cancellation,
and independent checkpoint branches.

Performance is evaluated using the unchanged benchmark
workloads and measurement boundaries.
