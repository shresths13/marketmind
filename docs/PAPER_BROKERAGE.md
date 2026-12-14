# MarketMind Paper Brokerage

## Overview

MarketMind integrates its native financial research
environment with Alpaca Paper Trading, providing
broker-connected portfolio monitoring, controlled
virtual order execution and persistent lifecycle auditing.

The brokerage integration is independent of the native
C++ simulation engine. Simulated research fills and
broker-reported paper orders are distinct.

## Architecture

User confirmation
    -> Local risk validation
    -> SQLite execution ledger
    -> Alpaca Paper Trading API
    -> Broker response and reconciliation
    -> Persistent execution audit

Streamlit provides the interactive interface.
Python implements brokerage communication, risk
validation and order lifecycle management.
SQLite preserves order attempts and audit events.

## Capabilities

- Account equity, cash and buying power monitoring
- Portfolio positions and recent brokerage orders
- Validated limit-order previews
- Explicitly confirmed paper order submission
- Controlled order cancellation
- Broker-side status reconciliation
- Persistent execution audit history
- Concurrent duplicate-order protection

## Security and execution controls

- Fixed Alpaca paper trading endpoint
- Credentials supplied through environment variables
- No credentials required for research-only use
- Order execution disabled by default in the UI
- Explicit confirmation before submission
- Whole-share limit buys only
- Maximum 10 shares per order
- Maximum $1,000 notional per order
- Account availability and cash validation
- HTTP redirect protection and request timeouts
- Sanitized brokerage errors
- Persistent order identifiers
- No automatic submission retries

## Configuration

Environment variables:

- MARKETMIND_PAPER_KEY
- MARKETMIND_PAPER_SECRET
- MARKETMIND_ENABLE_PAPER_ORDERS

The first two variables contain paper trading
credentials and must never be committed to Git.

Set MARKETMIND_ENABLE_PAPER_ORDERS to 1 only
when intentionally enabling the interactive order
controls in a trusted local environment.

The unified Docker terminal is available at:

http://127.0.0.1:8503

Research functionality works without brokerage
credentials.

## Validation evidence

A broker-connected paper order lifecycle was
successfully verified on December 11, 2026.

Test order:
- Symbol: AAPL
- Quantity: 1 share
- Limit price: $1.00
- Initial broker status: pending_new
- Reconciled status: new
- Cancellation request: accepted
- Final broker status: canceled
- Filled quantity: 0
- Persistent audit events: 7
- Real capital used: $0

The local release validation also passed:

- 204 Python regression tests
- 42 brokerage tests included in the above total
- 30 concurrent HTTP deployment smoke requests
- Non-root Docker runtime validation
- Persistent storage across container recreation

## Limitations

MarketMind is a research and engineering platform,
not a production trading system.

Paper execution does not establish real-world
execution quality, profitability or market impact.

Filled and partially filled order behavior has not
yet been validated against the external broker.

Duplicate protection applies to instances sharing
the same SQLite ledger and client order identifier.
It does not guarantee distributed exactly-once
execution or portfolio-wide exposure limits.

Host and Docker deployments maintain separate
ledgers. Do not enable execution in both simultaneously.

Uncertain submissions and cancellation outcomes
require reconciliation. If further cancellation is
necessary after an attempted cancellation, use the
Alpaca paper dashboard manually.

The UI execution flag is not a security boundary
for direct Python callers.

No real-money order routing is implemented.
