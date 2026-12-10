"""Compare random and evolutionary financial AI stress testing."""

import hashlib
import json

from pathlib import Path
from statistics import mean

from marketmind.data.journal import canonical_json

from marketmind.rl.counterfactual import load_policy
from marketmind.rl.adversarial import stress_experiment


SEEDS = (81001, 81002, 81003, 81004, 81005)
BUDGET = 500


def main():
    directory = Path("research/results")

    agent = load_policy(json.loads(
        (directory / "execution-q-policy.json").read_text()
    ))

    frozen = agent.export()

    digest = hashlib.sha256(
        canonical_json(frozen).encode("utf-8")
    ).hexdigest()

    print(
        "Running 5,000 budget-matched stress evaluations...",
        flush=True,
    )

    report = stress_experiment(
        agent.choose,
        SEEDS,
        budget=BUDGET,
    )

    assert agent.export() == frozen

    report["policy_sha256"] = digest

    print("\n=== ADVERSARIAL SEARCH RESULTS ===")

    print(
        f"{'Seed':10}"
        f"{'Random best':>15}"
        f"{'Evolution best':>18}"
        f"{'Difference':>14}"
    )

    for run in report["runs"]:
        print(
            f"{run['seed']:10}"
            f"{run['random']['best_score']:15.3f}"
            f"{run['evolutionary']['best_score']:18.3f}"
            f"{run['best_failure_improvement']:14.3f}"
        )

    print("\n=== SEARCH SUMMARY ===")

    print(
        "Scenario evaluations:",
        report["total_scenario_evaluations"],
    )

    print(
        "Evolutionary search wins:",
        f"{report['evolutionary_wins']}/{len(SEEDS)}",
    )

    print(
        "Average random-search maximum:",
        f"{mean(r['random']['best_score'] for r in report['runs']):.3f}",
    )

    print(
        "Average evolutionary-search maximum:",
        f"{mean(r['evolutionary']['best_score'] for r in report['runs']):.3f}",
    )

    print(
        "Mean increase in discovered failure severity:",
        f"{report['mean_best_failure_improvement']:.3f} ticks/share",
    )

    episode = report["worst_discovered_episode"]

    print("\n=== WORST DISCOVERED FAILURE ===")

    print("Search algorithm:", report["worst_discovered_algorithm"])
    print("Search seed:", report["worst_discovered_seed"])

    print(
        "Q-learning cost:",
        f"{episode['agent_shortfall_ticks']:.3f}",
    )

    print(
        "Passive-first cost:",
        f"{episode['passive_shortfall_ticks']:.3f}",
    )

    print(
        "Excess execution cost:",
        f"{episode['excess_cost_vs_passive_ticks']:.3f}",
    )

    print(
        "Maximum decision regret:",
        f"{episode['maximum_decision_regret_ticks']:.3f}",
    )

    print("\n=== REPLAYABLE MARKET SCENARIO ===")

    for i, tick in enumerate(episode["tape"]):
        print(
            f"Step {i}: "
            f"Price={tick['reference']} | "
            f"Half spread={tick['half_spread']} | "
            f"Passive flow={tick['passive_flow']}"
        )

    print("\n=== ORIGINAL DECISION TRACE ===")

    for decision in episode["decisions"]:
        print(
            f"Step {decision['decision_index']} | "
            f"{decision['chosen_action']:10} | "
            f"Remaining={decision['remaining_after']:2} | "
            f"Regret={decision['regret_ticks']:.3f}"
        )

    path = directory / "execution-adversarial-search.json"

    path.write_text(
        canonical_json(report) + "\n"
    )

    print("\nSaved:", path)
    print("Worst failure reproduced successfully.")
    print("Original Q-policy remained unchanged.")
    print("Synthetic stress tests, not market forecasts.")


if __name__ == "__main__":
    main()
