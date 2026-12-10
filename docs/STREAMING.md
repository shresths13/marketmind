# Real-Time Financial Data Streaming

## Architecture

A read-only WebSocket connection subscribes to trades
and quotes from the selected Alpaca market-data feed.

Authenticate and verify subscription acknowledgement
before processing market observations.

Receive batched messages and preserve decimal precision.

Persist each accepted batch through the transactional
financial event journal.

## Reliability

- Protocol keepalive through WebSocket ping and pong.
- Bounded connection and receive timeouts.
- Bounded exponential reconnection backoff.
- Authentication and resubscription after reconnecting.
- Explicit rejection of authentication and subscription errors.
- Deduplication of exact repeated observations.
- Separate synthetic and real-market databases.

Previously committed records survive disconnection.

## Feed observability

Session counters include observations, inserted records,
duplicates, reconnects, receive timeouts, and ignored messages.

Source-to-observation age includes provider delays, transport,
client buffering, processing delays and clock differences.

It is not an isolated network latency measurement.

An idle stream is not necessarily a failed connection.
Market schedules and per-symbol activity need separate monitoring.

## Run

    python -m pip install -r requirements-data.txt

    export PYTHONPATH="$PWD/build/python-bindings/python:$PWD"

    python scripts/stream_market_data.py --feed test --seconds 30

    python scripts/stream_market_data.py --feed iex --seconds 60

## Limitations

IEX is not consolidated US market coverage.

The test stream contains synthetic observations and must not
be used as real financial research data.

The initial client persists batches synchronously.
High-volume workloads require explicit backpressure evaluation.

Reconnection does not recover messages missed during outages.

Trade corrections and cancellation messages are counted but
not reconciled with the original observations.

HTTP and streaming observations currently have separate
source identities. Cross-feed deduplication is future work.

No full order-book reconstruction, brokerage order execution,
market-calendar classification, or persistent gap detection
is implemented.

Session durations are approximate because connection setup
and shutdown have separate timeouts.

## Provider documentation

https://docs.alpaca.markets/us/docs/streaming-market-data

https://docs.alpaca.markets/us/docs/real-time-stock-pricing-data
