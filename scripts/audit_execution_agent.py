"""Discover and reproduce counterfactual execution failures."""

import argparse
import hashlib
import json
import subprocess

from pathlib import Path

from marketmind.data.journal import canonical_json

from marketmind.rl.counterfactual import (
    load_policy,
    audit_scenarios,
)


AUDIT_SEEDS = range(60000, 60500)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--policy",
        type=Path,
        default=Path(
            "artifacts/research/execution-q-policy.json"
        ),
    )

    args = parser.parse_args()

    records = json.loads(args.policy.read_text())
    agent = load_policy(records)

    frozen = agent.export()

    fingerprint = hashlib.sha256(
        canonical_json(frozen).encode("utf-8")
    ).hexdigest()

    print("=== COUNTERFACTUAL AI FAILURE DISCOVERY ===")
    print("Frozen policy entries:", len(frozen))
    print("Policy SHA-256:", fingerprint)

    print(
        f"Auditing {len(AUDIT_SEEDS)} new scenarios...",
        flush=True,
    )

    report = audit_scenarios(
        agent.choose, AUDIT_SEEDS
    )

    assert agent.export() == frozen

    report["policy_sha256"] = fingerprint

    report["audit_seeds"] = [
        AUDIT_SEEDS.start,
        AUDIT_SEEDS.stop - 1,
    ]

    report["base_revision"] = subprocess.check_output(
        ["git", "rev-parse", "HEAD"],
        text=True,
    ).strip()

    report["market_type"] = "synthetic"
    report["method"] = (
        "single_action_intervention_frozen_continuation"
    )

    print("\n=== AUDIT SUMMARY ===")

    for key in (
        "scenarios",
        "decisions_audited",
        "counterfactual_rollouts",
        "positive_regret_decisions",
        "scenarios_with_positive_regret",
    ):
        print(f"{key:36} {report[key]:,}")

    print(
        "Positive regret rate: "
        f"{report['positive_regret_fraction']:.2%}"
    )

    print(
        "Mean agent cost: "
        f"{report['mean_agent_shortfall_ticks']:.3f}"
    )

    print(
        "Mean passive baseline cost: "
        f"{report['mean_passive_shortfall_ticks']:.3f}"
    )

    print(
        "Maximum decision regret: "
        f"{report['maximum_decision_regret_ticks']:.3f}"
        " ticks/share"
    )

    print("\n=== FAILURE ACTION TRANSITIONS ===")

    transitions = report["failure_action_transitions"]

    for name, count in sorted(
        transitions.items(),
        key=lambda item: (-item[1], item[0]),
    ):
        print(f"{name:30} {count:,}")

    worst = report["worst_decision"]
    episode = report["worst_decision_episode"]

    print("\n=== WORST COUNTERFACTUAL DECISION ===")
    print("Scenario seed:", episode["seed"])
    print("Decision index:", worst["decision_index"])
    print("Observed state:", worst["state"])
    print("Chosen action:", worst["chosen_action"])

    print(
        "Best realized alternative:",
        worst["best_realized_alternative"],
    )

    for action, cost in worst["alternative_costs"].items():
        print(f"{action:20} {cost:9.3f} ticks/share")

    print(
        "Realized regret:",
        f"{worst['regret_ticks']:.3f} ticks/share",
    )

    print("\n=== WORST EXECUTION TRACE ===")

    for decision in episode["decisions"]:
        print(
            f"Step {decision['decision_index']:2} | "
            f"{decision['chosen_action']:10} | "
            f"Filled {decision['filled']:2} | "
            f"Remaining {decision['remaining_after']:2} | "
            f"Regret {decision['regret_ticks']:7.3f}"
        )

    directory = Path("research/results")
    directory.mkdir(parents=True, exist_ok=True)

    report_path = (
        directory / "execution-counterfactual-audit.json"
    )

    policy_path = (
        directory / "execution-q-policy.json"
    )

    report_path.write_text(
        canonical_json(report) + "\n"
    )

    policy_path.write_text(
        canonical_json(frozen) + "\n"
    )

    print("\nSaved:", report_path)
    print("Saved:", policy_path)
    print("Original-action replay checks passed.")
    print("Frozen policy remained unchanged.")
    print("Counterfactual alternatives use hindsight.")
    print("Synthetic simulation only.")


if __name__ == "__main__":
    main()
