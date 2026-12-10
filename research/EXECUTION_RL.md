# Experiment 02: Checkpointable Reinforcement Learning

## Objective

Learn a fixed-quantity buy execution policy under synthetic
price changes, variable spreads, uncertain passive fills,
and a mandatory completion deadline.

## Native execution

Every submitted order, fill and cancellation is processed
through the existing C++20 exchange and financial ledger.

The Python environment checks cash accounting, executed
inventory and conservation after each decision.

## Agent

Tabular Q-learning with learning rate 0.15, discount 1,
and a decaying epsilon-greedy exploration schedule.

The finite-horizon objective is negative execution shortfall
per target share relative to the initial reference price.

The agent observes remaining time, remaining inventory,
current spread and recent reference-price direction.

Future prices and passive order flow are hidden from the policy.

## Evaluation

Train on 4000 seeded synthetic market scenarios.

Evaluate the frozen policy on 500 disjoint scenario seeds.

Compare against immediate aggressive execution,
paced aggressive execution, and passive-first execution.

All policies encounter identical exogenous tapes.

Report mean, median, 95th percentile and worst implementation
shortfall, completion rate, and paired cost differences.

## Counterfactual replay

Fork both the native simulation checkpoint and the Python
episode state.

Alternative decisions can be evaluated independently from the
same episode state and identical future exogenous tape.

The policy does not receive the hidden tape.

## Limitations

The environment uses synthetic reference prices and liquidity.

Quotes are replenished each decision period. Unfilled orders
are cancelled rather than carried across decision periods.

There is no persistent queue competition, market impact,
latency, commission, or calibrated participant behavior.

Final completion assumes sufficient displayed liquidity.

The reference-price process is exogenous to agent actions.

The initial tabular state representation is partially observable
and does not guarantee a globally optimal policy.

Historical market data and SEC disclosures are not yet connected
to this environment.

Evaluation on unseen seeds tests generalization within the same
synthetic generator, not performance in real financial markets.

The experiment does not support real-money trading.
