"""Generate scientific figures from frozen research reports."""

import json
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research/figures"
LOCAL = ROOT / "artifacts/research"
RESULTS = ROOT / "research/results"

plt.rcParams.update({
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "svg.hashsalt": "marketmind",
    "figure.facecolor": "white",
})

BLUE = "#2563eb"
TEAL = "#0d9488"
GRAY = "#94a3b8"
RED = "#dc2626"


def load(folder, name):
    return json.loads((folder / name).read_text())


def save(fig, name, note):
    fig.text(
        0.5, 0.025, note,
        ha="center", fontsize=9, wrap=True,
    )
    fig.tight_layout(rect=[0, 0.08, 1, 0.93])

    for ext in ("png", "svg"):
        path = OUT / f"{name}.{ext}"

        fig.savefig(
            path, dpi=300, bbox_inches="tight",
            metadata={"Date": None} if ext == "svg" else None,
        )

        if ext == "svg":
            path.write_text(
                "\n".join(
                    line.rstrip(" \t")
                    for line in path.read_text().splitlines()
                ) + "\n"
            )

        print("Saved:", path.relative_to(ROOT))

    plt.close(fig)


def bars(ax, labels, values, ylabel, colors=None):
    positions = np.arange(len(labels))
    ax.bar(
        positions, values,
        color=colors if colors is not None else BLUE,
        width=0.65,
    )
    ax.set_xticks(positions, labels, rotation=18, ha="right")
    ax.set_ylabel(ylabel)
    ax.axhline(0, color=GRAY, linewidth=0.8)
    ax.grid(axis="y", alpha=0.18)


def volatility():
    report = load(LOCAL, "volatility-report.json")
    models = [
        "historical_5d",
        "historical_20d",
        "ridge",
        "random_forest",
        "gradient_boosting",
    ]
    labels = [
        "Historical 5d",
        "Historical 20d",
        "Ridge",
        "Random forest",
        "Gradient boosting",
    ]

    colors = [
        GRAY, GRAY, TEAL, BLUE, BLUE
    ]

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))

    for ax, metric in zip(axes, ("mae", "rmse")):
        values = [
            report["test"][m]["aggregate"][metric] * 10000
            for m in models
        ]

        bars(
            ax, labels, values,
            f"{metric.upper()} (basis points)",
            colors,
        )

        ax.set_title(
            f"Held-out {metric.upper()}",
            fontweight="bold",
        )

    fig.suptitle(
        "MarketMind | Financial volatility forecasting",
        fontsize=17, fontweight="bold",
    )

    save(
        fig, "volatility-forecasting",
        "715 held-out observations. Ridge selected on validation MAE. "
        "Lower error is better; retrospective research.",
    )


def robustness():
    report = load(LOCAL, "volatility-robustness.json")

    fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))

    for i, result in enumerate(report["bootstrap"]):
        center = result["relative_improvement_pct"]
        low, high = result["improvement_interval_pct"]

        axes[0].errorbar(
            center, i,
            xerr=[[center-low], [high-center]],
            fmt="o", color=BLUE,
            capsize=5, markersize=8,
        )

    axes[0].set_yticks(
        range(len(report["bootstrap"])),
        [
            f'{r["block_length"]} sessions'
            for r in report["bootstrap"]
        ],
    )

    axes[0].axvline(0, linestyle="--", color=GRAY)
    axes[0].set_xlabel("Relative MAE improvement (%)")
    axes[0].set_title("Temporal block bootstrap")
    axes[0].grid(axis="x", alpha=0.18)

    symbols = list(report["instruments"])

    bars(
        axes[1], symbols,
        [
            report["instruments"][s]["improvement_pct"]
            for s in symbols
        ],
        "Relative MAE improvement (%)",
        TEAL,
    )

    axes[1].set_title("Improvement by instrument")

    fig.suptitle(
        "MarketMind | Statistical robustness",
        fontsize=17, fontweight="bold",
    )

    save(
        fig, "volatility-robustness",
        "Approximate 95% temporal block-bootstrap intervals. "
        "143 trading dates, five instruments and 715 observations.",
    )


def execution():
    report = load(LOCAL, "execution-rl-report.json")
    history = load(LOCAL, "historical-execution-replay.json")

    fig, axes = plt.subplots(2, 2, figsize=(13, 9))

    policies = [
        "immediate", "paced_aggressive",
        "passive_first", "q_learning",
    ]

    labels = [
        "Immediate", "Paced",
        "Passive-first", "Q-learning",
    ]

    for ax, metric, title in [
        (axes[0, 0], "mean_shortfall_ticks", "Mean cost"),
        (axes[0, 1], "p95_shortfall_ticks", "95th-percentile cost"),
    ]:
        bars(
            ax, labels,
            [report["policies"][p][metric] for p in policies],
            "Synthetic ticks/share",
            [GRAY, GRAY, TEAL, BLUE],
        )
        ax.set_title("Synthetic | " + title)

    overall = history["summaries"]["overall"]
    policies = ["immediate", "passive_first", "q_learning"]
    labels = ["Immediate", "Passive-first", "Q-learning"]

    for ax, metric, title in [
        (axes[1, 0], "mean_cost", "Mean cost"),
        (axes[1, 1], "cvar95_cost", "Worst 5% mean cost"),
    ]:
        bars(
            ax, labels,
            [overall[p][metric] for p in policies],
            "Basis points of arrival price",
            [GRAY, TEAL, BLUE],
        )
        ax.set_title("Historical prices | " + title)

    fig.suptitle(
        "MarketMind | Execution policy reliability",
        fontsize=17, fontweight="bold",
    )

    save(
        fig, "execution-policy-reliability",
        "500 synthetic scenarios and 3,855 historically driven scenarios. "
        "Separate cost units; historical execution fills remain simulated.",
    )


def neural():
    report = load(RESULTS, "execution-neural-report.json")

    policies = [
        "passive_first", "original_q",
        "ridge_fitted_q", "neural_fitted_q",
        "guarded_q", "immediate",
    ]

    labels = [
        "Passive-first", "Original Q",
        "Ridge FQ", "Neural FQ",
        "Guarded Q", "Immediate",
    ]

    fig, axes = plt.subplots(1, 2, figsize=(13, 6))

    for ax, section, title in [
        (axes[0], "broad_test", "Broad synthetic test"),
        (axes[1], "narrow_transfer", "Narrow transfer test"),
    ]:
        bars(
            ax, labels,
            [report[section][p]["risk_objective"] for p in policies],
            "Risk objective (ticks/share)",
            [TEAL, GRAY, BLUE, BLUE, BLUE, GRAY],
        )
        ax.set_title(title, fontweight="bold")

    fig.suptitle(
        "MarketMind | Learned policy generalization",
        fontsize=17, fontweight="bold",
    )

    save(
        fig, "neural-policy-generalization",
        "Lower risk objective is better. Passive-first was selected "
        "on validation; learned policies did not consistently improve it.",
    )


def adversarial():
    report = load(
        RESULTS, "execution-adversarial-search.json"
    )

    runs = report["runs"]
    random_scores = [r["random"]["best_score"] for r in runs]
    evolved_scores = [
        r["evolutionary"]["best_score"] for r in runs
    ]

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5))

    for r, e in zip(random_scores, evolved_scores):
        axes[0].plot(
            [0, 1], [r, e],
            marker="o", color=GRAY, alpha=0.8,
        )

    axes[0].plot(
        [0, 1],
        [mean(random_scores), mean(evolved_scores)],
        marker="o", color=BLUE,
        linewidth=3, markersize=9,
        label="Mean maximum",
    )

    axes[0].set_xticks([0, 1], ["Random", "Evolutionary"])
    axes[0].set_ylabel("Maximum excess cost (ticks/share)")
    axes[0].set_title("Budget-matched paired searches")
    axes[0].legend(frameon=False)

    improvements = [
        e-r for r, e in zip(random_scores, evolved_scores)
    ]

    bars(
        axes[1],
        [str(r["seed"]) for r in runs],
        improvements,
        "Additional discovered excess cost",
        TEAL,
    )

    axes[1].set_xlabel("Search seed")
    axes[1].set_title("Failure discovery improvement")

    fig.suptitle(
        "MarketMind | Adversarial AI stress testing",
        fontsize=17, fontweight="bold",
    )

    save(
        fig, "adversarial-failure-discovery",
        "Five paired search seeds, 500 evaluations per algorithm per seed. "
        "5,000 synthetic scenario evaluations in total.",
    )

    print("Random mean maximum:", mean(random_scores))
    print("Evolutionary mean maximum:", mean(evolved_scores))


def counterfactual():
    report = load(
        RESULTS, "execution-adversarial-search.json"
    )

    episode = report["worst_discovered_episode"]
    decisions = episode["decisions"]

    worst = max(
        decisions,
        key=lambda row: row["regret_ticks"],
    )

    costs = worst["alternative_costs"]
    actions = list(costs)

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5))

    bars(
        axes[0], actions,
        [costs[a] for a in actions],
        "Final shortfall (ticks/share)",
        [
            RED if a == worst["chosen_action"]
            else TEAL if a == worst["best_realized_alternative"]
            else GRAY
            for a in actions
        ],
    )

    axes[0].set_title(
        f'Intervention at decision {worst["decision_index"]}'
    )

    axes[1].bar(
        [d["decision_index"] for d in decisions],
        [d["regret_ticks"] for d in decisions],
        color=BLUE,
    )

    axes[1].set_xlabel("Decision index")
    axes[1].set_ylabel("Realized regret (ticks/share)")
    axes[1].set_title("Decision-level failure localization")

    fig.suptitle(
        "MarketMind | Counterfactual AI debugging",
        fontsize=17, fontweight="bold",
    )

    save(
        fig, "counterfactual-debugging",
        "Worst discovered synthetic episode. Alternatives use hindsight "
        "with frozen policy continuation, not prospective predictions.",
    )


def empirical_quotes():
    report = load(LOCAL, "empirical-quote-replay.json")
    overall = report["summaries"]["overall"]["policies"]

    policies = [
        "immediate", "passive_first",
        "q_learning", "guarded_q",
    ]
    labels = [
        "Immediate", "Passive-first",
        "Original Q", "Guarded Q",
    ]

    fig, axes = plt.subplots(1, 2, figsize=(12, 5.5))

    for ax, metric, title in [
        (axes[0], "mean_cost", "Mean execution cost"),
        (axes[1], "cvar95_cost", "Worst 5% mean cost"),
    ]:
        bars(
            ax, labels,
            [overall[p][metric] for p in policies],
            "Normalized basis points",
            [GRAY, TEAL, RED, BLUE],
        )

        ax.set_title(title)

    fig.suptitle(
        "MarketMind | Historical quote distribution shift",
        fontsize=17, fontweight="bold",
    )

    save(
        fig, "empirical-quote-reliability",
        "189 scenarios derived from 63 historical quote windows. "
        "IEX observations with synthetic fills; no actual trading outcomes.",
    )


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)

    volatility()
    robustness()
    execution()
    neural()
    adversarial()
    counterfactual()
    empirical_quotes()

    print("All experimental figures generated.")
