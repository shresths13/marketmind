# Experiment 06: Historically Driven Execution Replay

## Objective

Investigate frozen execution policies under historical
intraday equity price trajectories and controlled synthetic
liquidity conditions.

## Dataset

AAPL, NVDA and SPY, April 1 through April 11, 2025.

One-minute unadjusted Alpaca IEX bars.

Validate dataset integrity before evaluation.

Use the XNYS calendar to identify regular trading sessions.

Construct nonoverlapping eight-minute windows aligned to
the regular session opening. Exclude incomplete windows.

Do not bridge missing minutes or overnight boundaries.

## Simulation

Use each completed bar's closing price as the reference
for a subsequent simulated decision.

Normalize the first reference price to 10000 units.

Subsequent prices equal 10000 times their ratio to the
initial reference price, rounded to integer units.

One simulator price unit therefore represents one basis
point of the initial historical reference price.

The order execution prices and fills are synthetic, not
observed historical trades.

Apply three predetermined synthetic liquidity regimes
to every historical reference-price trajectory.

Keep the original Q-learning policy frozen.

Compare against passive-first and immediate execution.

## Failure discovery

Identify the episode with the largest excess Q-learning
execution cost relative to passive-first.

Restore native checkpoints and replay alternative actions
to reproduce the worst discovered failure.

## Limitations

Minute bars do not provide actual order-book state.

Historical spreads, queue position, market impact and
passive fill probabilities are not reconstructed.

The historical close is treated as an available reference
after bar completion. Simulated executions are not actual
fills at that closing price.

The same price paths appear under multiple liquidity regimes.
These evaluations are not independent market observations.

The original policy was trained in normalized synthetic units.
Performance here is an exploratory transfer experiment.

The selected date range and instruments do not represent
all market conditions.

IEX is one exchange rather than consolidated US equity data.

No real-world profitability or execution-quality guarantees
are supported.

Provider-derived individual trajectories and experiment
outputs remain in ignored local artifacts.
