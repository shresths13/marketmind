# Exchange Core Provenance

Upstream project:
https://github.com/shresths13/hft-matching-engine

Original pinned revision:
1f930fd41af26420c15537b02f82fa7f3f5dfc89

## Imported components

- include/order.hpp
- include/order_book.hpp
- src/order_book.cpp
- tests/test_order_book.cpp

These files were imported directly from the pinned Git revision
without implementation changes.

MarketMind builds the exchange as a standalone C++20 static
library and preserves the original correctness tests.

## Integration rationale

Reuse the established price-time priority matching implementation
rather than maintain two independently developed exchange engines.

## Known limitations

The upstream engine does not provide complete snapshot restoration,
agent-level portfolio accounting, event scheduling, or policy state.

Internal cancellation indices contain list iterators. Copying the
order book is explicitly disabled.

Future snapshot implementations must reconstruct internal indices
and preserve resting order priority and previously used order IDs.

The upstream tracked file listing did not contain a license file.
Redistribution rights and licensing must be confirmed before
public release.

## Modification policy

Subsequent changes to imported components must be documented.
The original revision remains the reference for provenance and
behavioral comparison.

## MarketMind modifications

Extended the upstream order book interface with logical state
capture and restoration.

The implementation lives in cpp/src/exchange_snapshot.cpp.
The original matching and cancellation algorithms are unchanged.

New regression tests validate FIFO preservation, historical ID
preservation, independent memory ownership, and restored indices.

The MarketMind integration also introduces a private
active-state transaction clone and history ownership transfer.

These extensions are implemented in
cpp/src/exchange_transaction.cpp.

The upstream public matching and cancellation algorithms
remain unchanged.

MarketMind additionally implements private read-only matching
preview and prepared in-place exchange mutation in
cpp/src/exchange_execution.cpp.

The original public submission algorithm is retained as a
behavioral reference for differential testing.
