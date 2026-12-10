"""Train and evaluate a synthetic execution RL baseline."""

import json
import math

from collections import Counter
from pathlib import Path
from statistics import mean, median

from marketmind.data.journal import canonical_json

from marketmind.rl.execution import generate_tape

from marketmind.rl.qlearning import (
    QPolicy,
    immediate,
    passive_first,
    paced_aggressive,
    run_policy,
)


TRAIN_SEEDS = range(10000, 14000)
TEST_SEEDS = range(50000, 50500)


def summarize(results):
    values = sorted(
        result["shortfall"] for result in results
    )

    actions = Counter(
        decision["action"]
        for result in results
        for decision in result["decisions"]
    )

    return {
        "episodes": len(results),
        "mean_shortfall_ticks": mean(values),
        "median_shortfall_ticks": median(values),
        "p95_shortfall_ticks": values[
            math.ceil(0.95 * len(values)) - 1
        ],
        "worst_shortfall_ticks": max(values),
        "completion_rate": mean(
            result["filled"] == 12
            for result in results
        ),
        "mean_execution_steps": mean(
            result["steps"] for result in results
        ),
        "actions": dict(actions),
    }


def main():
    assert not set(TRAIN_SEEDS) & set(TEST_SEEDS)

    agent = QPolicy(seed=42)

    print(
        f"Training on {len(TRAIN_SEEDS):,} "
        "synthetic market scenarios...",
        flush=True,
    )

    agent.train(TRAIN_SEEDS)

    frozen_policy = agent.export()

    policies = {
        "immediate": immediate,
        "paced_aggressive": paced_aggressive,
        "passive_first": passive_first,
        "q_learning": agent.choose,
    }

    results = {name: [] for name in policies}

    for seed in TEST_SEEDS:
        tape = generate_tape(seed)

        for name, policy in policies.items():
            results[name].append(
                run_policy(tape, policy)
            )

    assert agent.export() == frozen_policy

    summaries = {
        name: summarize(values)
        for name, values in results.items()
    }

    print("\n=== RL EXECUTION EVALUATION ===")
    print("Training scenarios:", len(TRAIN_SEEDS))
    print("Evaluation scenarios:", len(TEST_SEEDS))
    print("Learned state-action pairs:", len(agent.values))

    print()
    print(
        f"{'Policy':20}"
        f"{'Mean cost':>12}"
        f"{'P95 cost':>12}"
        f"{'Worst cost':>12}"
        f"{'Completion':>14}"
    )

    for name, summary in summaries.items():
        print(
            f"{name:20}"
            f"{summary['mean_shortfall_ticks']:12.3f}"
            f"{summary['p95_shortfall_ticks']:12.3f}"
            f"{summary['worst_shortfall_ticks']:12.3f}"
            f"{summary['completion_rate']:14.2%}"
        )

    print("\n=== Q-LEARNING PAIRED COMPARISONS ===")

    comparisons = {}

    candidate = results["q_learning"]

    for name, baseline in results.items():
        if name == "q_learning":
            continue

        savings = [
            b["shortfall"] - a["shortfall"]
            for a, b in zip(candidate, baseline)
        ]

        comparisons[name] = {
            "mean_savings_ticks": mean(savings),
            "win_fraction": mean(x > 0 for x in savings),
            "tie_fraction": mean(x == 0 for x in savings),
        }

        print(
            f"{name:20} | "
            f"Mean savings: {mean(savings):.3f} ticks/share | "
            f"Win rate: {mean(x > 0 for x in savings):.2%}"
        )

    report = {
        "train_seeds": [
            TRAIN_SEEDS.start, TRAIN_SEEDS.stop - 1
        ],
        "test_seeds": [
            TEST_SEEDS.start, TEST_SEEDS.stop - 1
        ],
        "learned_state_action_pairs": len(agent.values),
        "policies": summaries,
        "paired_comparisons": comparisons,
        "market_type": "synthetic",
    }

    directory = Path("artifacts/research")
    directory.mkdir(parents=True, exist_ok=True)

    (directory / "execution-rl-report.json").write_text(
        canonical_json(report) + "\n"
    )

    (directory / "execution-q-policy.json").write_text(
        canonical_json(frozen_policy) + "\n"
    )

    print("\nSaved RL report and learned policy.")
    print("Costs are synthetic price ticks per share.")
    print("Lower execution shortfall is better.")
    print("No real-money trading or profitability claims.")


if __name__ == "__main__":
    main()
