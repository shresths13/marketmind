"""Evaluate frozen execution policies on historical price paths."""

import hashlib
import json

from pathlib import Path

from marketmind.data.journal import canonical_json
from marketmind.rl.counterfactual import load_policy
from marketmind.rl.historical_replay import replay_dataset


def find_dataset():
    matches = []

    for path in Path(
        "artifacts/market-data"
    ).glob("historical-*.json"):

        dataset = json.loads(path.read_text())
        request = dataset["request"]

        if (
            request["timeframe"] == "1Min"
            and request["start"] == "2025-04-01T00:00:00Z"
            and request["end"] == "2025-04-11T23:59:59Z"
            and request["feed"] == "iex"
            and request["adjustment"] == "raw"
            and set(request["symbols"].split(","))
                == {"AAPL", "NVDA", "SPY"}
        ):
            matches.append((path, dataset))

    if not matches:
        raise RuntimeError(
            "Required historical minute dataset not found"
        )

    hashes = {
        dataset["content_sha256"]
        for _, dataset in matches
    }

    if len(hashes) != 1:
        raise RuntimeError(
            "Multiple different matching datasets; "
            "explicit dataset selection required"
        )

    return sorted(
        matches, key=lambda item: str(item[0])
    )[-1]


def main():
    path, dataset = find_dataset()

    policy_path = Path(
        "research/results/execution-q-policy.json"
    )

    agent = load_policy(
        json.loads(policy_path.read_text())
    )

    frozen = agent.export()

    print("Dataset:", path)
    print("Historical bars:", len(dataset["records"]))
    print("Running historical scenario replay...", flush=True)

    report = replay_dataset(dataset, agent.choose)

    assert agent.export() == frozen

    report["policy_sha256"] = hashlib.sha256(
        canonical_json(frozen).encode("utf-8")
    ).hexdigest()

    print("\n=== HISTORICAL MARKET REPLAY ===")

    for key in (
        "source_bars",
        "historical_windows",
        "skipped_windows",
        "scenario_count",
        "policy_evaluations",
    ):
        print(f"{key:25} {report[key]:,}")

    print("\n=== OVERALL POLICY RESULTS ===")

    overall = report["summaries"]["overall"]

    for name in (
        "q_learning",
        "passive_first",
        "immediate",
    ):
        row = overall[name]

        print(
            f"{name:16} | "
            f"Mean={row['mean_cost']:8.3f} | "
            f"P95={row['p95_cost']:8.3f} | "
            f"CVaR95={row['cvar95_cost']:8.3f}"
        )

    print("\n=== PERFORMANCE BY MARKET CONDITION ===")

    for group, result in report["summaries"].items():
        if group == "overall":
            continue

        print(
            f"{group:20} | "
            f"Q excess cost: "
            f"{result['paired']['mean_excess_cost']:8.3f} | "
            f"Win rate: "
            f"{result['paired']['q_learning_win_fraction']:.2%}"
        )

    worst = report["worst_episode"]

    print("\n=== WORST HISTORICAL-PATH FAILURE ===")
    print("Symbol:", worst["symbol"])
    print("Session:", worst["session"])
    print("Liquidity regime:", worst["regime"])
    print("Excess execution cost:", worst["gap"])

    audit = worst["counterfactual_audit"]

    print(
        "Maximum decision regret:",
        audit["maximum_decision_regret_ticks"],
    )

    directory = Path("artifacts/research")
    directory.mkdir(parents=True, exist_ok=True)

    output = directory / "historical-execution-replay.json"

    output.write_text(
        canonical_json(report) + "\n"
    )

    print("\nSaved locally:", output)
    print("Frozen policy unchanged.")
    print("Historical prices; synthetic execution conditions.")
    print("Cost units: basis points of arrival price.")
    print("Not actual historical fills or trading profits.")


if __name__ == "__main__":
    main()
