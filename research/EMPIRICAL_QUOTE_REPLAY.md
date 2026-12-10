# Experiment 08: Distribution Shift in Financial AI

## Objective

Evaluate the frozen Q-learning agent under historical
IEX quote-derived market conditions and investigate
whether an unseen-state-action fallback improves robustness.

## Data and simulation

Verify the historical quote calibration fingerprint.

Use seven nonoverlapping eight-minute windows per
instrument and one-hour session, excluding incomplete
or invalid windows. Four trailing samples are unused.

Normalize reference midpoints relative to the initial
quote midpoint, which is represented by 10000 units.

Round normalized midpoints and half-spreads to integer
simulator units. Minimum half-spread is one unit.

One simulator unit approximates one basis point of the
arrival midpoint.

The simulator spread limit is extended from 100 to 1000
to accommodate observed wide-spread scenarios.

The original synthetic generator and learned Q-table
remain unchanged.

All fills and passive-flow conditions remain synthetic.

## Policies

Compare original Q-learning, passive-first, immediate
aggressive execution and guarded Q-learning.

Guarded Q-learning falls back to passive-first if the
chosen state-action pair is absent from the Q-table.

The guard is a support heuristic, not a formal safety
guarantee. It does not establish adequate visitation
counts or detect every type of distribution shift.

## Evaluation

Report mean execution shortfall, P95 cost, worst-five-
percent mean cost and paired policy comparisons.

Separately report scenarios containing half-spreads
outside the training set {1, 2, 4} and scenarios
containing half-spreads exceeding the previous
simulator limit of 100.

Replay the worst original Q-learning failure using
the native counterfactual debugger.

## Limitations

The quote sample is exploratory and was selected partly
using previous historical failure observations.

Quotes are from IEX, not the consolidated market.

Quote-condition flags and potential anomalous wide
spreads require further investigation.

Historical quote age is not network latency.

Quantization approximates observed bid and ask prices.

The simulator does not reconstruct historical queue
positions, displayed executable size or actual fills.

Repeated liquidity scenarios share the same quote paths
and must not be treated as independent observations.

No policy is assumed to outperform the baselines.

The raw provider data and individual quote-derived
trajectories remain in ignored local artifacts.

No real-money trading is supported.
