# Historical Financial Datasets

## Initial research universe

AAPL, NVDA, MSFT, TSLA and SPY.

Daily stock bars from January 2024 through December 9, 2026.

The fixed universe is suitable for an initial engineering
experiment, not a representative universe of US equities.

## Collection

Request historical bars from the Alpaca IEX endpoint.

Follow pagination until the provider returns no continuation
token. Detect repeated tokens and bound total requests.

Validate price relationships, timestamps, volume, requested
symbols, interval boundaries and duplicate records.

Conflicting duplicate observations are rejected.

## Provenance

Preserve source endpoint, request parameters, schema version,
collection timestamps and per-symbol record counts.

Calculate a SHA-256 digest over the normalized dataset content.

Save datasets atomically using temporary files.

Provider credentials are never included in dataset metadata.

## Temporal integrity

Historical backfill is kept separate from the live journal.

Historical prices downloaded today do not prove that the same
values were available at historical decision times.

A separate availability model is required for historical
evaluation. Features must exclude unfinished bars and future
information. Labels may use future outcomes only during training
and evaluation, never as decision-time inputs.

## Limitations

IEX represents one exchange, not consolidated US market data.

Raw prices are not adjusted for splits, dividends or other
corporate actions.

Ticker mapping is disabled; entity continuity is not guaranteed.

Missing sessions, incomplete coverage and corporate actions
require additional validation before research use.

A successful paginated download does not establish completeness
against the exchange calendar.

Dataset hashes detect content changes but do not authenticate
the provider or all collection metadata.

No real-money execution is supported.

Raw provider datasets remain local and must not be redistributed
without appropriate permissions.

## Reference

https://docs.alpaca.markets/us/reference/stockbars
