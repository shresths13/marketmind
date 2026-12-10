# Exchange Snapshot Contract

## Representation

An exchange snapshot contains resting orders and the complete
history of previously accepted order identifiers.

Resting orders are captured in canonical order:

1. Bids in descending price order.
2. Asks in ascending price order.
3. FIFO order within each price level.

Historical identifiers are sorted in ascending order.

## Restoration

Restore a new independent exchange from logical data.

Reconstruct price levels, linked lists, cancellation indices,
and historical identifier membership.

Never serialize or copy internal iterators or memory addresses.

Reject malformed states, duplicate identifiers, invalid resting
orders, noncanonical price ordering, missing historical IDs,
and crossed order books.

## Complexity

For N resting orders and H historical identifiers:

- Snapshot capture: O(N + H log H).
- Snapshot storage: O(N + H).
- Restoration: expected O(N log L + H), where L is the
  number of distinct price levels, under normal hash behavior.

The historical ID collection grows with accepted order count.
Long-running workloads require additional memory analysis.

## Guarantees and limitations

Restored exchanges have independent memory ownership.
Price-time priority and historical ID restrictions are preserved.

FIFO ordering within a price level is represented by vector order;
it cannot be independently validated without additional metadata.

This is an in-memory exchange snapshot, not a serialized checkpoint
of the complete simulation.

Ledger state, reservations, event queues, random streams and policy
state must also be captured before claiming complete replay.

The cost of rebuilding the exchange must be benchmarked before
using full snapshots on every transaction.

The upstream exchange's depth aggregation arithmetic has not yet
been hardened against arbitrary unbounded order quantities.
