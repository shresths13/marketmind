# Experiment 07: Empirical Quote Calibration

## Objective

Measure observed historical bid-ask spreads and quote
freshness before integrating empirical quote conditions
into the native financial AI execution simulator.

## Dataset

Alpaca historical IEX quotes for AAPL, NVDA and SPY.

April 1, April 9 and April 11, 2025.

09:30 through 10:30 Eastern Daylight Time.

This exploratory sample includes a session identified
during the earlier historical failure analysis.

## Temporal sampling

Evaluate 60 minute-boundary decision timestamps per
instrument and session.

Select the latest quote strictly before each timestamp.

Reject quotes older than 30 seconds and quotes with
invalid prices or displayed sizes.

Do not substitute older valid quotes for a more recent
invalid quote.

Record missing, stale and invalid observations separately.

## Spread measurement

Midpoint = (bid + ask) / 2.

Spread in basis points = 10000 * (ask - bid) / midpoint.

Report median, 95th percentile and maximum spreads
and quote ages for valid observations.

Retain historical provider data and dataset fingerprints
in ignored local artifacts.

## Limitations

IEX is not the consolidated US market.

Displayed quote sizes are retained in provider units and
do not establish executable quantities or fill probabilities.

Quote conditions are retained in the source records but
are not yet classified in this exploratory study.

Sampling at minute boundaries differs from sampling
individual quote updates.

Historical data may contain revisions and do not establish
actual historical decision-time availability.

This study does not reconstruct order queues, latency,
market impact or actual financial execution outcomes.

No real-money trading is supported.

## Reference

https://docs.alpaca.markets/us/reference/stockquotes-1
