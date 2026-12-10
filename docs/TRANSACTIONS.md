# Atomic Market Execution

## Transaction boundary

The integrated market coordinates three components:

- Exchange and price-time priority matching.
- Financial ledger and trade settlement.
- Order ownership and capital reservations.

For each submission, construct an independent staged state,
reserve capital, execute matching, settle each trade, consume
reservations, and verify financial conservation.

Publish the new state using a non-throwing pointer swap.

If any operation fails, destroy the staged state and retain
the original market unchanged.

Cancellation uses the same staged-state approach and requires
order ownership.

## Failure semantics

A rejected transaction does not alter:

- Resting orders or execution priority.
- Cash or asset balances.
- Outstanding reservations.
- Historical order identifier membership.

If a multi-fill transaction encounters a prohibited self-trade,
the entire submission is rejected, including earlier valid fills.

This is a deliberately simplified market policy.

## Performance trade-off

Full-state staging favors correctness over throughput.

The cost includes copying accounts and reservations, capturing
historical order identifiers, and rebuilding the exchange.

The implementation is a correctness reference, not a production
low-latency transaction engine.

Future optimization should compare a mutation journal,
transactional undo logs, and incremental state reconstruction
against this reference implementation.

## Current restrictions

- Single-asset market.
- Limit orders only.
- Zero execution fees.
- No leverage, short selling, or self-trades.
- Sequential, in-memory execution.
- No crash-durable transaction journal.
- No integrated event scheduling yet.

## Validation

Tests cover multi-level matching, partial fills, settlement,
price improvement, capital exhaustion, ownership restrictions,
historical identifiers, and atomic rollback after a later fill fails.
