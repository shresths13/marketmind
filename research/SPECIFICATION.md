# MarketMind Research Specification

## 1. Primary research question

Can automated counterfactual stress testing identify reproducible,
small-magnitude market interventions that expose weaknesses in
financial decision-making policies?

## 2. Secondary research questions

- Does adaptive scenario search outperform random search under
  equivalent simulation budgets?
- Does training on discovered failures improve robustness on
  independently generated, held-out scenarios?
- What trade-offs arise between normal-market performance and
  adverse-market resilience?
- Can deterministic replay support reliable regression testing
  across policy versions?

## 3. Hypotheses

H1: Adaptive search discovers threshold-violating policy failures
more efficiently than budget-matched random search.

H2: Intervention minimization reduces perturbation magnitude
while preserving the specified failure condition.

H3: Robustness-aware training reduces held-out tail losses
relative to standard training.

H4: Identical simulator versions, configurations, initial states,
and random streams reproduce identical event histories within
the supported execution environment.

These are testable hypotheses, not established findings.

## 4. Experimental framework

Independent variables:

- Market volatility and liquidity.
- Order-flow imbalance.
- Transaction costs.
- Execution latency.
- Market regime transitions.
- Agent policy and training procedure.
- Scenario-search algorithm.

Dependent variables:

- Net portfolio profit and loss.
- Maximum drawdown.
- Conditional value at risk.
- Inventory exposure.
- Execution slippage.
- Failure discovery rate.
- Evaluations required to discover failure.
- Intervention magnitude.
- Simulation throughput and replay correctness.

## 5. Failure definition

A failure is a predefined violation of a risk or performance
constraint, such as excessive drawdown, inventory exposure,
or realized portfolio loss.

Thresholds must be documented and fixed before each evaluation.
Accounting and simulator invariant violations are engineering
defects and must be reported separately from policy failures.

## 6. Counterfactual methodology

Each intervention starts from a captured market snapshot containing
the exchange state, agent portfolios, pending events, simulation
clock, policy state, and required random generator states.

Baseline and intervention runs should share equivalent exogenous
random streams where meaningful.

Endogenous agent actions may diverge after intervention.

Counterfactual conclusions apply to the specified simulator,
not automatically to real financial markets.

## 7. Baselines

- Random policy.
- Inventory-aware market-making policy.
- Momentum policy.
- Standard reinforcement learning policy.
- Budget-matched random scenario search.

More complex models must justify their additional complexity
through controlled evaluation.

## 8. Statistical integrity

- Separate training, validation, and final evaluation scenarios.
- Preserve held-out scenarios from tuning and model selection.
- Record all random seeds and experiment configurations.
- Compare methods using equivalent evaluation budgets.
- Report unsuccessful experiments and negative results.
- Report effect sizes and uncertainty estimates.
- Use paired comparisons where experimental design permits.
- Treat independent simulation seeds, not individual correlated
  market events, as the primary replication units where appropriate.

## 9. Engineering invariants

- Cash and asset accounting must reconcile after every execution,
  including explicitly modeled fees and external flows.
- Orders cannot execute beyond available quantities.
- Price-time priority must be preserved.
- Simulation time must be monotonic.
- Snapshot restoration must preserve required simulator state.
- Invalid actions must have explicit, documented behavior.
- Identical supported replay inputs must reproduce event histories.

## 10. Initial scope

A single-asset, discrete-event, simulated limit order book market
with multiple independent agents.

CPU-first development with no mandatory paid cloud services.

Distributed execution, additional assets, and more sophisticated
market dynamics are extensions rather than initial requirements.

## 11. Limitations

Synthetic markets cannot fully reproduce real market behavior.
Market impact, latency, behavioral assumptions, and liquidity
models require explicit documentation.

Research novelty must be established against existing literature.

Cross-platform bitwise reproducibility is not assumed.

## 12. Release criteria

- Verified simulator correctness.
- Reproducible benchmark suite.
- Documented baseline policies.
- Controlled adversarial evaluation.
- Held-out robustness experiments.
- Automated tests and continuous integration.
- Transparent research report and limitations.
