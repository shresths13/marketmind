# Experiment 05: Evolutionary Financial AI Stress Testing

## Objective

Determine whether evolutionary scenario search can discover
more severe execution-policy failures than random testing
under an identical simulator evaluation budget.

The frozen Q-learning policy is the audit target.

Passive-first is the reference execution policy.

## Stress scenario space

Eight decision periods with an initial reference price of
10000 ticks.

Each price increment is bounded between -7 and +7 ticks.

Half-spreads belong to {1, 2, 4} ticks.

Passive execution flow is bounded between zero and four shares.

Random search independently samples these variables.

Evolutionary search mutates existing scenarios while preserving
the same constraints, maintaining an elite population of 20
and using a 15 percent random exploration probability.

## Objective function

Maximize the difference between Q-learning implementation
shortfall and passive-first implementation shortfall.

Positive values indicate that Q-learning performed worse.

This is a relative failure objective, not an estimate of
the maximum absolute loss across all financial policies.

## Evaluation

Five independent search seeds.

Each algorithm receives 500 unique scenario evaluations per run
and starts with the same seeded initial population.

Duplicate proposals are not counted as simulator evaluations.

Report maximum discovered failure severity and best-so-far
search trajectories for both algorithms.

Replay the strongest discovered failure using native
checkpoints and single-action counterfactual interventions.

The original learned policy remains frozen.

## Limitations

The bounded stress space differs from the original training
generator because price increments can vary independently.

The scenarios are intentionally optimized for poor outcomes.

They are not representative market observations and cannot
estimate the probability of real-world financial failures.

Five search repetitions provide descriptive comparisons,
not a reliable significance test.

The search budget counts unique objective evaluations,
not wall-clock time or counterfactual replay work.

The algorithm does not establish a globally worst scenario.

No actual market orders are placed.
