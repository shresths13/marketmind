# Experiment 03: Counterfactual Policy Failure Discovery

## Motivation

The initial Q-learning execution agent outperformed two
aggressive execution heuristics on mean shortfall but
underperformed passive-first execution.

The objective is to investigate failures rather than
conceal unfavorable policy comparisons.

## Protocol

Freeze the existing learned Q-table.

Audit 500 new scenario seeds, 60000 through 60499,
disjoint from the initial training and evaluation seeds.

At every visited decision:

1. Capture the native simulator and Python episode state.
2. Restore independent branches for every feasible action.
3. Force one action in each branch.
4. Resume the unchanged learned policy until completion.
5. Compare realized final execution costs.

The original-action branch must reproduce the final
original episode cost.

## Decision regret

Regret is the difference between the chosen-action
continuation cost and the lowest realized continuation
cost among feasible single-action interventions.

The original chosen action is included among alternatives,
so regret is nonnegative.

This is hindsight-conditioned, realized one-step regret.

It is not an estimate of expected regret under the agent's
information set, nor a globally optimal policy comparison.

## Evaluation

Report the number of audited decisions, rollouts,
positive-regret decisions and affected episodes.

Compare costs against the passive-first baseline.

Retain the worst decision and ten worst relative-cost
episodes with their synthetic tapes and complete traces.

The frozen synthetic policy and generated audit evidence
are versioned for independent reproduction.

## Reproduce

    export PYTHONPATH="$PWD/build/python-bindings/python:$PWD"

    python scripts/audit_execution_agent.py \
        --policy research/results/execution-q-policy.json

## Limitations

The audit shares the original synthetic market generator.

Future exogenous market conditions are held fixed.

This is not a causal estimate of interventions in actual
financial markets with endogenous market impact.

The alternative action is selected using realized future
outcomes and is not necessarily knowable at decision time.

Regrets across decisions must not be added to estimate
attainable episode savings.

No policy retraining or live order placement is performed.

The initial audit searches a fixed seed range rather than
optimizing adversarial market scenarios.
