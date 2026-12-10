"""Decision-level counterfactual analysis of frozen execution policies."""

import math

from collections import Counter
from dataclasses import asdict
from statistics import mean

from .execution import (
    Action,
    ExecutionEnvironment,
    available_actions,
    generate_tape,
)

from .qlearning import (
    QPolicy,
    passive_first,
    run_policy,
)


def load_policy(records):
    policy = QPolicy()

    for row in records:
        state = tuple(row["state"])

        if len(state) != 4 or any(
            type(value) is not int for value in state
        ):
            raise ValueError("Invalid policy state")

        steps, remaining, spread, direction = state

        if not (
            1 <= steps <= 8
            and 1 <= remaining <= 12
            and spread in (1, 2, 4)
            and direction in (-1, 0, 1)
        ):
            raise ValueError("Unexpected policy state")

        action = Action[row["action"]]
        value = float(row["q_value"])

        if action not in available_actions(state):
            raise ValueError("Unavailable policy action")

        if not math.isfinite(value):
            raise ValueError("Invalid Q-value")

        key = (state, action)

        if key in policy.values:
            raise ValueError("Duplicate state-action pair")

        policy.values[key] = value

    if not policy.values:
        raise ValueError("Empty learned policy")

    return policy


def continue_episode(environment, policy):
    while not environment.done:
        state = environment.observation()
        environment.step(policy(state))

    return environment.implementation_shortfall()


def evaluate_alternative(environment, action, policy):
    """Force one decision, then resume the original policy."""

    branch = environment.fork()

    branch.step(action)

    return continue_episode(branch, policy)


def audit_episode(tape, policy):
    environment = ExecutionEnvironment(tape)

    decisions = []

    while not environment.done:
        state = environment.observation()
        chosen = Action(policy(state))

        original_index = environment.index
        original_remaining = environment.remaining
        original_cost = environment.total_cost

        alternatives = {
            action.name: evaluate_alternative(
                environment, action, policy
            )
            for action in available_actions(state)
        }

        if (
            environment.index != original_index
            or environment.remaining != original_remaining
            or environment.total_cost != original_cost
        ):
            raise RuntimeError("Counterfactual state contamination")

        chosen_cost = alternatives[chosen.name]

        best_action = min(
            alternatives,
            key=lambda name: (
                alternatives[name],
                name != chosen.name,
                name,
            ),
        )

        best_cost = alternatives[best_action]

        regret = max(0.0, chosen_cost - best_cost)

        _, _, _, info = environment.step(chosen)

        decisions.append({
            "decision_index": original_index,
            "state": list(state),
            "chosen_action": chosen.name,
            "best_realized_alternative": best_action,
            "chosen_cost_ticks": chosen_cost,
            "best_cost_ticks": best_cost,
            "regret_ticks": regret,
            "alternative_costs": alternatives,
            "filled": info["filled"],
            "remaining_after": info["remaining"],
        })

    final_cost = environment.implementation_shortfall()

    for decision in decisions:
        if not math.isclose(
            decision["chosen_cost_ticks"],
            final_cost,
            rel_tol=0,
            abs_tol=1e-9,
        ):
            raise RuntimeError(
                "Original-action replay does not reproduce outcome"
            )

    baseline = run_policy(tape, passive_first)

    return {
        "agent_shortfall_ticks": final_cost,
        "passive_shortfall_ticks": baseline["shortfall"],
        "excess_cost_vs_passive_ticks": (
            final_cost - baseline["shortfall"]
        ),
        "decisions": decisions,
        "maximum_decision_regret_ticks": max(
            row["regret_ticks"] for row in decisions
        ),
        "tape": [asdict(tick) for tick in tape],
    }


def audit_scenarios(policy, seeds):
    seeds = tuple(seeds)

    if not seeds or len(seeds) != len(set(seeds)):
        raise ValueError("Expected unique scenario seeds")

    episodes = []

    for seed in seeds:
        result = audit_episode(
            generate_tape(seed), policy
        )

        result["seed"] = seed
        episodes.append(result)

    decisions = [
        (episode["seed"], decision)
        for episode in episodes
        for decision in episode["decisions"]
    ]

    failures = [
        (seed, row)
        for seed, row in decisions
        if row["regret_ticks"] > 1e-9
    ]

    transitions = Counter(
        f'{row["chosen_action"]}'
        f' -> {row["best_realized_alternative"]}'
        for _, row in failures
    )

    failures.sort(
        key=lambda item: (
            -item[1]["regret_ticks"],
            item[0],
            item[1]["decision_index"],
        )
    )

    ranked_episodes = sorted(
        episodes,
        key=lambda row: (
            -row["excess_cost_vs_passive_ticks"],
            row["seed"],
        ),
    )

    by_seed = {
        episode["seed"]: episode
        for episode in episodes
    }

    worst_seed, worst_decision = (
        failures[0] if failures else decisions[0]
    )

    return {
        "scenarios": len(episodes),
        "decisions_audited": len(decisions),
        "counterfactual_rollouts": sum(
            len(row["alternative_costs"])
            for _, row in decisions
        ),
        "positive_regret_decisions": len(failures),
        "positive_regret_fraction": (
            len(failures) / len(decisions)
        ),
        "scenarios_with_positive_regret": sum(
            episode["maximum_decision_regret_ticks"] > 1e-9
            for episode in episodes
        ),
        "mean_agent_shortfall_ticks": mean(
            episode["agent_shortfall_ticks"]
            for episode in episodes
        ),
        "mean_passive_shortfall_ticks": mean(
            episode["passive_shortfall_ticks"]
            for episode in episodes
        ),
        "maximum_decision_regret_ticks": max(
            row["regret_ticks"]
            for _, row in decisions
        ),
        "failure_action_transitions": dict(transitions),
        "top_policy_failures": ranked_episodes[:10],
        "worst_decision": worst_decision,
        "worst_decision_episode": by_seed[worst_seed],
    }
