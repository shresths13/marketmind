# Experiment 04: Conservative Counterfactual Policy Learning

## Motivation

The original Q-learning policy underperformed passive-first
execution and exhibited unfavorable tail outcomes.

The counterfactual debugger revealed costly decisions
without establishing that those mistakes were predictable.

This experiment tests whether conditional counterfactual
cost estimates support a better execution policy.

## Learning

Use 1500 new synthetic scenario seeds.

Generate visited states using a mixture of passive-first,
immediate aggressive execution and the frozen Q-policy.

For each feasible alternative action, compare its realized
completion cost with the passive-first action, using identical
native checkpoints and passive-first continuation policies.

Aggregate paired cost differences by observable state
and action.

The deployed policy does not receive future tape values.

## Conservative action selection

Require at least 20 training observations for an alternative.

Score each alternative using its average paired excess cost
plus a nonnegative weight times average positive excess cost.

Only deviate from passive-first when the estimated score
indicates an advantage exceeding 0.1 ticks per target share.

The minimum-support threshold is a heuristic, not a
statistical confidence guarantee.

## Evaluation

Compare risk penalty weights 0, 0.5 and 1 on 500 validation
scenarios. Include passive-first as a valid candidate.

Select by 75 percent mean execution cost plus 25 percent
mean cost of the worst five percent of episodes.

Evaluate the frozen selection on 1000 additional scenarios.

Report mean, empirical 95th percentile, worst-five-percent
mean, worst outcome and paired comparisons.

All costs are in synthetic price ticks per target share.

## Limitations

Counterfactual action values use passive-first continuation.

Repeated deviations may produce a different state distribution
and need not improve the deployed policy.

Training observations share a synthetic generator and state
representation. The learned estimates are not unbiased causal
effects in real financial markets.

The downside penalty during action selection is distinct
from the episode-level tail metric used for model selection.

The experiment is not calibrated to real market liquidity.
No profitability, real-money trading or global optimality
claims are supported.

The passive-first fallback may be selected if none of the
learned candidates offers better validation performance.

All outcomes, including negative results, are retained.
