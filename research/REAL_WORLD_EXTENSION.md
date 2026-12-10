# Real-World Market Intelligence Extension

Status: Proposed

## Research objective

Evaluate financial AI policies using reproducible
simulations informed by observed market conditions and
publicly available financial disclosures.

## Execution modes

1. Synthetic simulation: controlled experiments.
2. Historical observation replay: recorded external events.
3. Counterfactual simulation: modeled alternative outcomes.
4. Live observation: streaming public market information.
5. Paper trading: simulated execution against supported feeds.

Observed historical events and modeled outcomes must be
clearly distinguished.

## Temporal integrity

Store event time, public information availability time,
and system ingestion time separately.

Historical policy evaluation must exclude information
unavailable at the simulated decision time.

SEC acceptance timestamps are not automatically equivalent
to actual public availability or local receipt timestamps.

Record observed publication and ingestion evidence where
available, and document conservative assumptions otherwise.

Keep the deterministic logical clock separate from
wall-clock and provider timestamps.

## Planned data sources

- Public stock trades and quotes from licensed providers.
- SEC EDGAR filings and public Form 4 disclosures.
- Public corporate announcements and financial news.
- Economic releases from appropriate public sources.

## Research requirements

- Point-in-time data joins.
- Missing-data and stale-feed detection.
- Out-of-order event handling.
- Leakage-resistant chronological evaluation.
- Transaction-cost and latency sensitivity.
- Explicit modeling assumptions for market impact.
- Reproducible provenance and dataset versions.

Public insider transactions must not be confused with
illegal trading or evidence of wrongdoing.

No confidential information or real-money order execution
is required.

## References

- SEC EDGAR APIs:
  https://www.sec.gov/search-filings/edgar-application-programming-interfaces

- ABIDES:
  https://github.com/abides-sim/abides

- HftBacktest:
  https://hftbacktest.readthedocs.io/

Provider coverage, licensing, cost, and market-data
availability must be verified before implementation.
