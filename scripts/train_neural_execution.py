"""Train, freeze and evaluate fitted-Q execution policies."""

import hashlib
import json

from functools import partial
from pathlib import Path

import numpy as np

from marketmind.data.journal import canonical_json

from marketmind.rl.execution import generate_tape

from marketmind.rl.counterfactual import load_policy

from marketmind.rl.qlearning import (
    immediate,
    passive_first,
    run_policy,
)

from marketmind.rl.quote_replay import guarded_action

from marketmind.rl.risk_policy import (
    summarize_costs,
    paired_comparison,
    select_candidate,
)

from marketmind.rl.neural_policy import (
    broad_tape,
    collect_transitions,
    fit_finite_horizon,
    FrozenNeuralPolicy,
)


TRAIN = range(90000, 91500)
VALIDATION = range(92000, 92500)
TEST = range(93000, 94000)
NARROW = range(94000, 94500)


def evaluate(seeds, policies, generator):
    costs = {name: [] for name in policies}

    for seed in seeds:
        tape = generator(seed)

        for name, policy in policies.items():
            result = run_policy(tape, policy)

            if result["filled"] != 12:
                raise RuntimeError("Incomplete execution")

            costs[name].append(result["shortfall"])

    return {
        name: summarize_costs(values)
        for name, values in costs.items()
    }, costs


def print_table(title, scores):
    print(f"\n=== {title} ===")

    print(
        f"{'Policy':20}"
        f"{'Mean':>10}"
        f"{'P95':>10}"
        f"{'CVaR95':>10}"
        f"{'Worst':>10}"
        f"{'Risk score':>12}"
    )

    for name, row in scores.items():
        print(
            f"{name:20}"
            f"{row['mean_cost']:10.3f}"
            f"{row['p95_cost']:10.3f}"
            f"{row['cvar95_cost']:10.3f}"
            f"{row['worst_cost']:10.3f}"
            f"{row['risk_objective']:12.3f}"
        )


def main():
    combined = list(TRAIN) + list(VALIDATION)
    combined += list(TEST) + list(NARROW)

    if len(combined) != len(set(combined)):
        raise RuntimeError("Scenario split overlap")

    directory = Path("research/results")

    original = load_policy(json.loads(
        (directory / "execution-q-policy.json").read_text()
    ))

    original_weights = original.export()

    print(
        "Collecting native counterfactual transitions...",
        flush=True,
    )

    transitions = collect_transitions(TRAIN)

    print(
        "Training transitions:",
        f"{len(transitions):,}",
        flush=True,
    )

    neural, neural_diagnostics = fit_finite_horizon(
        transitions, "neural"
    )

    ridge, ridge_diagnostics = fit_finite_horizon(
        transitions, "ridge"
    )

    weights = neural.export_neural()

    frozen = FrozenNeuralPolicy(weights)

    for row in transitions[::97]:
        state = row.state

        expected = neural.action_costs(state)
        actual = frozen.action_costs(state)

        np.testing.assert_allclose(
            list(expected.values()),
            list(actual.values()),
            rtol=1e-9,
            atol=1e-9,
        )

    print("Portable neural inference verified.")

    candidates = {
        "passive_first": passive_first,
        "neural_fitted_q": frozen.choose,
        "ridge_fitted_q": ridge.choose,
    }

    validation, _ = evaluate(
        VALIDATION, candidates, broad_tape
    )

    selected = select_candidate(validation)

    print_table("VALIDATION RESULTS", validation)
    print("\nFrozen selection:", selected)

    policies = {
        **candidates,
        "original_q": original.choose,
        "guarded_q": partial(guarded_action, original),
        "immediate": immediate,
    }

    print(
        "\nEvaluating broad held-out scenarios...",
        flush=True,
    )

    test, costs = evaluate(
        TEST, policies, broad_tape
    )

    print_table("BROAD HELD-OUT RESULTS", test)

    narrow, _ = evaluate(
        NARROW, policies, generate_tape
    )

    print_table("NARROW TRANSFER RESULTS", narrow)

    paired = {}

    for name in (
        "neural_fitted_q",
        "ridge_fitted_q",
        "guarded_q",
    ):
        paired[name] = paired_comparison(
            costs[name],
            costs["passive_first"],
        )

    print("\n=== PAIRED COMPARISONS ===")

    for name, result in paired.items():
        print(
            f"{name:20} | "
            f"Savings={result['mean_savings']:.3f} | "
            f"Win rate={result['win_fraction']:.2%}"
        )

    print("\n=== NEURAL TRAINING DIAGNOSTICS ===")

    for stage, result in neural_diagnostics.items():
        print(
            f"Stage {stage} | "
            f"Transitions={result['transitions']:,} | "
            f"RMSE={result['training_rmse']:.3f} | "
            f"Convergence warning="
            f"{result['convergence_warning']}"
        )

    assert original.export() == original_weights
    assert neural.export_neural() == weights

    weight_digest = hashlib.sha256(
        canonical_json(weights).encode("utf-8")
    ).hexdigest()

    report = {
        "market_type": "synthetic",
        "training_seeds": [TRAIN.start, TRAIN.stop - 1],
        "validation_seeds": [
            VALIDATION.start, VALIDATION.stop - 1
        ],
        "test_seeds": [TEST.start, TEST.stop - 1],
        "narrow_seeds": [NARROW.start, NARROW.stop - 1],
        "transition_count": len(transitions),
        "selected_candidate": selected,
        "selection_metric": "risk_objective",
        "validation": validation,
        "broad_test": test,
        "narrow_transfer": narrow,
        "paired_comparisons": paired,
        "neural_diagnostics": neural_diagnostics,
        "ridge_diagnostics": ridge_diagnostics,
        "neural_weights_sha256": weight_digest,
    }

    (directory / "execution-neural-weights.json").write_text(
        canonical_json(weights) + "\n"
    )

    (directory / "execution-neural-report.json").write_text(
        canonical_json(report) + "\n"
    )

    print("\nSaved portable neural weights and research report.")
    print("All evaluated orders completed.")
    print("Original policies remained frozen.")
    print("Synthetic execution outcomes only.")


if __name__ == "__main__":
    main()
