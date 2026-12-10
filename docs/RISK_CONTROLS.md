# Pre-trade Risk Controls

## Reservations

Buy orders reserve limit price multiplied by remaining quantity.
Sell orders reserve the remaining asset quantity.

Available balances equal settled balances minus reservations.

Reservations do not change settled cash or inventory.

## Partial fills

A partial fill consumes the corresponding reserved quantity.
For buys, the reservation is released at the original limit
price while settlement occurs at the execution price.

Favorable execution prices therefore release additional
available cash.

## Cancellation

Only an order's owner may cancel its reservation.
Cancellation releases the entire remaining reservation.

## Complexity

Ordered maps index reservations by order identifier and
aggregate reserved balances by agent identifier.

Lookup, insertion, and removal have logarithmic complexity.

## Initial scope and limitations

Only limit orders and zero-fee reservations are supported.
Fees require additional reserved cash before integration.

This component does not independently execute or settle trades.

The integrated runtime must validate execution prices, order
ownership, self-trade restrictions, and order ID uniqueness.

Settlement and reservation changes must be coordinated
atomically with exchange mutations.

Historical order ID uniqueness is enforced by the exchange,
not by the active reservation index.
