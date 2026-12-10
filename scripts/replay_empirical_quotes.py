"""Evaluate frozen policies against empirical quote paths."""

import argparse
import hashlib
import json

from pathlib import Path

from marketmind.data.journal import canonical_json
from marketmind.rl.counterfactual import load_policy
from marketmind.rl.quote_replay import evaluate_quotes


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dataset", type=Path, required=True
    )

    args = parser.parse_args()

    dataset = json.loads(args.dataset.read_text())

    agent = load_policy(json.loads(
        Path(
            "research/results/execution-q-policy.json"
        ).read_text()
    ))

    frozen = agent.export()

    print("Running empirical quote replay...", flush=True)

    report = evaluate_quotes(dataset, agent)

    assert agent.export() == frozen

    report["policy_sha256"] = hashlib.sha256(
        canonical_json(frozen).encode("utf-8")
    ).hexdigest()

    print("\n=== EMPIRICAL QUOTE REPLAY ===")

    for name in (
        "historical_quote_count",
        "quote_samples",
        "historical_windows",
        "skipped_windows",
        "scenarios",
        "policy_evaluations",
    ):
        print(f"{name:28} {report[name]:,}")

    print("\n=== DISTRIBUTION SHIFT ANALYSIS ===")

    for name, count in report["decision_counts"].items():
        print(f"{name:28} {count:,}")

    for group, result in report["summaries"].items():
        print(f"\n=== {group.upper()} ===")

        for name, row in result["policies"].items():
            print(
                f"{name:18} | "
                f"Mean={row['mean_cost']:9.3f} | "
                f"P95={row['p95_cost']:9.3f} | "
                f"CVaR95={row['cvar95_cost']:9.3f}"
            )

    overall = report["summaries"]["overall"]

    print("\n=== GUARDED POLICY COMPARISON ===")

    print(
        "Mean savings vs original Q-learning:",
        overall["guarded_vs_original"]["mean_savings"],
    )

    print(
        "Mean savings vs passive-first:",
        overall["guarded_vs_passive"]["mean_savings"],
    )

    worst = report["worst_episode"]

    print("\n=== WORST EMPIRICAL QUOTE FAILURE ===")
    print("Instrument:", worst["symbol"])
    print("Session:", worst["session"])
    print("Liquidity:", worst["liquidity"])
    print("Costs:", worst["costs"])
    print("Excess execution cost:", worst["excess_cost"])

    print(
        "Maximum decision regret:",
        worst["audit"]["maximum_decision_regret_ticks"],
    )

    output = Path(
        "artifacts/research/empirical-quote-replay.json"
    )

    output.parent.mkdir(
        parents=True, exist_ok=True
    )

    output.write_text(
        canonical_json(report) + "\n"
    )

    print("\nSaved locally:", output)
    print("Frozen original policy unchanged.")
    print("Native counterfactual replay verified.")
    print("Historical quotes; synthetic fills.")
    print("Costs expressed in normalized basis points.")


if __name__ == "__main__":
    main()
