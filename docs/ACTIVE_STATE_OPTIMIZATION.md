# Two-Phase Exchange Execution

## Motivation

Previous optimizations eliminated historical order ID
reconstruction but continued copying every resting order
for each market transaction.

## Design

1. Copy financial balances and reservations.
2. Reserve capital for the incoming order.
3. Preview price-time matching without mutating the exchange.
4. Validate all settlements and reservation changes.
5. Prepare allocations for any new resting order.
6. Apply fills directly to affected exchange orders.
7. Publish validated financial state.

The private preview and commit methods require sequential
access to an unchanged exchange between both phases.

Allocation failures during preparation roll back temporary
resting orders and index entries.

After preparation, exchange mutation requires no additional
allocation. Financial publication uses move assignments
verified as non-throwing at compile time.

## Complexity

Exchange preview and execution traverse affected resting
orders rather than cloning the complete active order book.

Hash index operations are expected constant time, subject
to ordinary hash behavior and occasional rehashing.

Price level lookup and insertion depend on the number
of distinct price levels.

Financial accounts and reservations are still copied.

Cancellation retains the previous staged-state approach.

## Differential testing

Compare the optimized market against a full-state reference
using the original exchange submission algorithm.

For every randomized operation, compare execution outcomes,
fills, canonical order book state, historical identifiers,
settled balances, and available balances.

The reference shares the ledger and reservation components.
It is not a wholly independent implementation of all
financial invariants.

## Limitations

Sequential, in-memory, zero-fee, limit-order simulation.

No concurrent writers, durable transaction journal, or
crash recovery.

Allocation-failure injection remains future work.

The optimization must pass regression and sanitizer tests
before performance claims are accepted.
