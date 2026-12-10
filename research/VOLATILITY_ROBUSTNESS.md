# Dependence-Aware Volatility Forecast Evaluation

## Objective

Assess uncertainty in the previously observed forecasting
improvement without retraining or selecting new models.

The frozen comparison is Ridge regression against the
validation-selected twenty-session historical baseline.

## Methodology

Construct a balanced date-by-instrument panel of paired
absolute forecast errors.

Circular block bootstrap resampling uses consecutive
trading-date positions with wraparound.

All instruments and both forecast methods share the same
sampled date indices, preserving contemporaneous dependence
and short-range dependence within blocks.

Use 10,000 repetitions for block lengths of 5, 10 and 20
sessions, with a fixed seed of 42.

Ten sessions is the primary length for this robustness analysis.
The other lengths provide sensitivity comparisons.

Report percentile intervals for absolute and relative MAE
improvement, together with the positive-resample fraction.

The positive-resample fraction is not a p-value.

## Cross-instrument robustness

Report relative improvement for each instrument.

Recalculate the pooled forecast error after excluding each
instrument in turn.

This is a sensitivity analysis of fixed predictions, not
leave-one-instrument-out model training.

## Limitations

This is post-hoc robustness analysis of an already inspected
held-out partition, not a new independent confirmation.

Bootstrap intervals assume sufficiently stable dependence
properties. Financial regime changes may violate them.

Only 143 forecast dates are available, limiting precision.

The bootstrap does not capture all training uncertainty,
provider revisions or historical universe selection bias.

The five instruments are correlated and are not a representative
sample of all US equities.

No model tuning or profitability inference is permitted.

Provider-derived individual predictions and generated reports
remain local in the ignored artifacts directory.

## Reference

https://bashtage.github.io/arch/bootstrap/timeseries-bootstraps.html
