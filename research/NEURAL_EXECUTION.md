# Experiment 09: Neural Fitted-Q Execution

## Objective

Investigate whether function approximation improves
financial execution decisions across a broader synthetic
spread distribution.

## Environment

Reuse the native C++ matching and settlement simulator.

The new synthetic generator uses half-spreads ranging
from 1 to 256 normalized ticks, with varying price drift
and passive-flow conditions.

It is motivated by the earlier distribution-shift
experiment but is not fitted to historical quote data.

## Counterfactual transition collection

Use 1500 new development scenario seeds.

Visit states under a mixture of passive-first,
immediate execution and random feasible actions.

At every visited state, fork the native simulator for
each feasible action and collect its incremental cost
and successor observation.

Do not reveal future tape values to the learned policy.

## Fitted Q-learning

Fit separate action-value models for each of eight
remaining-time stages, working backward from the
mandatory execution deadline.

The Bellman target is incremental cost plus minimum
predicted successor cost, with zero continuation cost
for completed episodes.

Compare Ridge regression with a two-hidden-layer neural
network using identical transitions and observable inputs.

Use action-specific feature blocks containing a constant,
normalized remaining quantity, log-transformed spread
and recent price direction.

The neural network has hidden layers of size 24 and 16.

Record convergence warnings rather than assuming every
network has converged.

## Evaluation

Use 500 validation scenarios to select between neural
fitted Q, Ridge fitted Q and passive-first according to
the existing risk-weighted execution objective.

Evaluate all fixed policies on 1000 new broad scenarios
and 500 separate scenarios from the original narrow
synthetic generator.

Include the original and guarded Q-learning policies
and immediate execution as reference policies.

Retain unfavorable as well as favorable outcomes.

## Portable inference

Export neural parameters to plain JSON.

Verify that NumPy inference reproduces scikit-learn
predictions before evaluating the frozen network.

Do not require executable pickle artifacts.

## Limitations

The observable state remains partially observable.

Fitted Q-learning does not guarantee optimality.

The transition dataset covers visited states, not every
possible simulator state.

Successor action-value estimates may extrapolate beyond
well-supported training observations.

Comparisons with the original Q-policy combine changes
in training distribution and learning method.

The controlled Ridge comparison better isolates the
effect of function approximation.

The synthetic environment assumes replenished quotes,
synthetic fills and guaranteed final execution.

No real-market profitability or safety guarantees
are supported.

## Reference

Ernst, Geurts and Wehenkel (2005).
Tree-Based Batch Mode Reinforcement Learning.
Journal of Machine Learning Research, 6, 503-556.

https://www.jmlr.org/papers/v6/ernst05a.html
