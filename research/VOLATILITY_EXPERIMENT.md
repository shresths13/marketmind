# Experiment 01: Financial Volatility Forecasting

## Research question

Can machine learning improve five-session volatility
forecasts relative to simple historical-volatility baselines?

## Features

One-day log return, five- and twenty-session momentum,
five- and twenty-session root-mean-square returns,
intraday log price range and overnight log price gap.

Features use only the current completed bar and preceding
bars from the same instrument.

## Forecast target

Root-mean-square close-to-close log returns across
the next five trading sessions.

This is a daily-return-based volatility proxy,
not high-frequency realized volatility.

The target is not annualized.

## Data quality

Use split-adjusted daily IEX bars.

Compare dates against the XNYS session calendar.
Never forward-fill missing sessions.
Exclude windows containing missing bars.

Retain source hashes, calendar version and coverage reports.

## Evaluation protocol

Use chronological train, validation and test partitions.

Partition by date across the complete instrument universe.
Purge training and validation labels that extend across
subsequent partition boundaries.

Fit preprocessing exclusively on training observations.

Compare historical-volatility baselines, a regularized
linear model and a nonlinear ML model.

Report errors separately for each instrument and in aggregate.
Account for overlapping five-session forecast labels
when assessing statistical uncertainty.

## Limitations

The fixed instrument universe is not representative
of the full equity market.

Retrospective split-adjusted data may contain provider
revisions and are not verified point-in-time data.

Scale-invariant features reduce sensitivity to uniform
historical split rescaling but do not prove historical
availability.

Use completed bars under an assumed retrospective
availability model. Do not assume execution at their close.

Dividend adjustments, historical universe selection,
SEC feature alignment and high-frequency volatility
remain future experiments.

Do not use the live journal's recent SEC observations
as historical model inputs before their recorded availability.

No real-money trading or profitability claims.
