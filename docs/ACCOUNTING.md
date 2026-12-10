# Financial Accounting Contract

## Monetary representation

Cash balances use signed 64-bit integer monetary units.
Asset quantities use unsigned 64-bit integers.

Execution prices represent monetary units per asset unit.
Trade notional is execution price multiplied by quantity.

All potentially overflowing arithmetic is checked.

## Settlement

For quantity q, price p, and buyer and seller fees fb and fs:

- Buyer cash decreases by p*q + fb.
- Buyer inventory increases by q.
- Seller cash increases by p*q - fs.
- Seller inventory decreases by q.
- The exchange fee account increases by fb + fs.

Fees must be nonnegative.
Seller fees cannot exceed the trade notional.

## Conservation

Aggregate agent cash plus collected exchange fees equals
total registered cash funding.

Aggregate agent inventory equals total registered asset funding.

Agent registration represents explicitly recorded funding.

## Transaction integrity

All prospective balances and arithmetic are validated before
mutating account state.

Rejected transactions leave account balances and fees unchanged.

## Initial restrictions

- No borrowing, leverage, or short selling.
- No negative account balances.
- No self-trades.
- No fractional asset units.
- No fee rebates.

The current implementation is an in-memory balance ledger,
not a persistent transaction journal.

## Integration boundary

This ledger currently settles standalone transactions.

The exchange integration must enforce ownership, available
balances, and reservations before accepting orders.

A matching-engine mutation must never be followed by an
unrecoverable settlement rejection.

Outstanding-order reservations, market-order affordability,
self-trade prevention, transaction journaling, portfolio valuation,
and snapshot integration remain future work.
