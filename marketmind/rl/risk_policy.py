"""Conservative counterfactual policy improvement."""

import math

from collections import defaultdict
from statistics import mean

from .execution import (
    Action,
    ExecutionEnvironment,
    available_actions,
    generate_tape,
)

from .counterfactual import evaluate_alternative

from .qlearning import (
    passive_first,
    immediate,
    run_policy,
)


MIN_SUPPORT = 20
MIN_ADVANTAGE = 0.1
RISK_WEIGHTS = (0.0, 0.5, 1.0)


def episode_examples(tape, behavior):
    """Collect paired continuation costs at visited states."""

    environment = ExecutionEnvironment(tape)
    examples = []

    while not environment.done:
        state = environment.observation()

        baseline = passive_first(state)

        if len(available_actions(state)) > 1:

            reference = evaluate_alternative(
                environment,
                baseline,
                passive_first,
            )

            for action in available_actions(state):
                if action == baseline:
                    continue

                alternative = evaluate_alternative(
                    environment,
                    action,
                    passive_first,
                )

                examples.append((
                    state,
                    action,
                    alternative - reference,
                ))

        environment.step(behavior(state))

    return examples


def learn_estimates(seeds, q_policy):
    """Learn conditional cost differences on development tapes."""

    observations = defaultdict(list)

    behaviors = (
        passive_first,
        immediate,
        q_policy,
    )

    for index, seed in enumerate(seeds):
        behavior = behaviors[index % len(behaviors)]

        examples = episode_examples(
            generate_tape(seed),
            behavior,
        )

        for state, action, delta in examples:
            observations[(state, action)].append(delta)

    estimates = {}

    for key, values in observations.items():
        estimates[key] = {
            "support": len(values),
            "mean_delta": mean(values),
            "mean_downside": mean(
                max(0.0, value)
                for value in values
            ),
        }

    return estimates


def choose_action(
    state,
    estimates,
    risk_weight,
    min_support=MIN_SUPPORT,
):
    """Choose a supported improvement or retain the baseline."""

    if not math.isfinite(risk_weight) or risk_weight < 0:
        raise ValueError("Invalid risk weight")

    if min_support < 1:
        raise ValueError("Invalid minimum support")

    baseline = passive_first(state)

    chosen = baseline
    best_score = -MIN_ADVANTAGE

    for action in available_actions(state):
        if action == baseline:
            continue

        estimate = estimates.get((state, action))

        if (
            estimate is None
            or estimate["support"] < min_support
        ):
            continue

        score = (
            estimate["mean_delta"]
            + risk_weight * estimate["mean_downside"]
        )

        if score < best_score:
            chosen = action
            best_score = score

    return chosen


def summarize_costs(costs):
    values = sorted(float(x) for x in costs)

    if not values or not all(
        math.isfinite(x) for x in values
    ):
        raise ValueError("Invalid cost observations")

    tail_count = max(
        1, math.ceil(0.05 * len(values))
    )

    average = mean(values)
    tail = mean(values[-tail_count:])

    return {
        "episodes": len(values),
        "mean_cost": average,
        "p95_cost": values[
            math.ceil(0.95 * len(values)) - 1
        ],
        "cvar95_cost": tail,
        "worst_cost": values[-1],
        "risk_objective": (
            0.75 * average + 0.25 * tail
        ),
    }


def evaluate_policies(seeds, policies):
    seeds = tuple(seeds)

    if not seeds or len(seeds) != len(set(seeds)):
        raise ValueError("Expected unique scenario seeds")

    costs = {
        name: [] for name in policies
    }

    for seed in seeds:
        tape = generate_tape(seed)

        for name, policy in policies.items():
            result = run_policy(tape, policy)

            if result["filled"] != 12:
                raise RuntimeError(
                    "Execution did not complete"
                )

            costs[name].append(result["shortfall"])

    summaries = {
        name: summarize_costs(values)
        for name, values in costs.items()
    }

    return summaries, costs


def select_candidate(summaries):
    """Use validation outcomes exclusively."""

    return min(
        summaries,
        key=lambda name: (
            summaries[name]["risk_objective"],
            name != "passive_first",
            name,
        ),
    )


def paired_comparison(candidate, baseline):
    if len(candidate) != len(baseline) or not candidate:
        raise ValueError("Mismatched scenario outcomes")

    savings = [
        reference - proposed
        for proposed, reference
        in zip(candidate, baseline)
    ]

    return {
        "mean_savings": mean(savings),
        "win_fraction": mean(
            value > 1e-9 for value in savings
        ),
        "tie_fraction": mean(
            abs(value) <= 1e-9
            for value in savings
        ),
    }


def export_estimates(estimates):
    return [
        {
            "state": list(state),
            "action": action.name,
            **estimate,
        }
        for (state, action), estimate
        in sorted(estimates.items())
    ]
