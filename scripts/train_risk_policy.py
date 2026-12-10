"""Evaluate counterfactual policy improvement on disjoint seeds."""

import hashlib
import json

from functools import partial
from pathlib import Path

from marketmind.data.journal import canonical_json

from marketmind.rl.counterfactual import load_policy

from marketmind.rl.qlearning import (
    immediate,
    passive_first,
)

from marketmind.rl.risk_policy import (
    MIN_SUPPORT,
    RISK_WEIGHTS,
    choose_action,
    evaluate_policies,
    export_estimates,
    learn_estimates,
    paired_comparison,
    select_candidate,
)


TRAIN = range(70000, 71500)
VALIDATION = range(72000, 72500)
TEST = range(73000, 74000)


def print_scores(title, scores):
    print(f"\n=== {title} ===")

    print(
        f"{'Policy':24}"
        f"{'Mean':>10}"
        f"{'P95':>10}"
        f"{'CVaR95':>10}"
        f"{'Worst':>10}"
        f"{'Risk score':>12}"
    )

    for name, row in scores.items():
        print(
            f"{name:24}"
            f"{row['mean_cost']:10.3f}"
            f"{row['p95_cost']:10.3f}"
            f"{row['cvar95_cost']:10.3f}"
            f"{row['worst_cost']:10.3f}"
            f"{row['risk_objective']:12.3f}"
        )


def main():
    assert not set(TRAIN) & set(VALIDATION)
    assert not set(TRAIN) & set(TEST)
    assert not set(VALIDATION) & set(TEST)

    prior_policy = json.loads(
        Path(
            "research/results/execution-q-policy.json"
        ).read_text()
    )

    agent = load_policy(prior_policy)
    frozen_q = agent.export()

    q_sha256 = hashlib.sha256(
        canonical_json(frozen_q).encode("utf-8")
    ).hexdigest()

    print(
        "Learning from 1,500 new counterfactual scenarios...",
        flush=True,
    )

    estimates = learn_estimates(
        TRAIN, agent.choose
    )

    supported = sum(
        row["support"] >= MIN_SUPPORT
        for row in estimates.values()
    )

    print("Estimated state-action pairs:", len(estimates))
    print("Sufficiently supported pairs:", supported)

    candidates = {
        "passive_first": passive_first,
    }

    for weight in RISK_WEIGHTS:
        candidates[f"risk_{weight:.1f}"] = partial(
            choose_action,
            estimates=estimates,
            risk_weight=weight,
        )

    print("Evaluating validation scenarios...", flush=True)

    validation, _ = evaluate_policies(
        VALIDATION, candidates
    )

    selected = select_candidate(validation)

    print_scores("VALIDATION RESULTS", validation)

    print("\nFrozen validation selection:", selected)

    policies = {
        "passive_first": passive_first,
        "immediate": immediate,
        "q_learning": agent.choose,
        "selected_policy": candidates[selected],
    }

    print(
        "\nEvaluating 1,000 independent test scenarios...",
        flush=True,
    )

    test, costs = evaluate_policies(TEST, policies)

    assert agent.export() == frozen_q

    print_scores("HELD-OUT TEST RESULTS", test)

    comparison = paired_comparison(
        costs["selected_policy"],
        costs["passive_first"],
    )

    print("\n=== PAIRED TEST COMPARISON ===")

    print(
        "Mean savings vs passive-first:",
        f"{comparison['mean_savings']:.3f} ticks/share",
    )

    print(
        "Win rate:",
        f"{comparison['win_fraction']:.2%}",
    )

    print(
        "Tie rate:",
        f"{comparison['tie_fraction']:.2%}",
    )

    tail_reduction = (
        test["passive_first"]["cvar95_cost"]
        - test["selected_policy"]["cvar95_cost"]
    )

    print(
        "Worst-5% mean cost reduction:",
        f"{tail_reduction:.3f} ticks/share",
    )

    report = {
        "market_type": "synthetic",
        "q_policy_sha256": q_sha256,
        "training_seeds": [TRAIN.start, TRAIN.stop - 1],
        "validation_seeds": [
            VALIDATION.start, VALIDATION.stop - 1
        ],
        "test_seeds": [TEST.start, TEST.stop - 1],
        "estimated_pairs": len(estimates),
        "supported_pairs": supported,
        "minimum_support": MIN_SUPPORT,
        "selection_objective": (
            "0.75 * mean_cost + 0.25 * cvar95_cost"
        ),
        "selected_candidate": selected,
        "validation": validation,
        "test": test,
        "paired_comparison": comparison,
        "tail_cost_reduction": tail_reduction,
    }

    directory = Path("research/results")
    directory.mkdir(parents=True, exist_ok=True)

    report_path = directory / "execution-risk-policy-report.json"
    estimates_path = directory / "execution-risk-estimates.json"

    report_path.write_text(
        canonical_json(report) + "\n"
    )

    estimates_path.write_text(
        canonical_json(
            export_estimates(estimates)
        ) + "\n"
    )

    print("\nSaved:", report_path)
    print("Saved:", estimates_path)

    print("Frozen original Q-policy unchanged.")
    print("All evaluated orders completed.")
    print("Synthetic scenarios only.")


if __name__ == "__main__":
    main()
