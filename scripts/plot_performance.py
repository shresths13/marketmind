"""Reproduce paired performance optimization figures."""

import csv
from collections import defaultdict
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "research" / "figures"

WORKLOADS = [
    "fresh",
    "moderate_history",
    "large_history",
    "deep_book",
]

LABELS = [
    "Fresh",
    "Moderate history",
    "Large history",
    "Deep order book",
]


def paired_speedups(filename):
    groups = defaultdict(list)

    path = ROOT / "benchmarks" / "results" / filename

    with path.open() as source:
        for row in csv.DictReader(source):
            if row["metric"] != "event_step":
                continue

            key = (
                row["workload"],
                row["pair"],
                row["version"],
            )

            groups[key].append(
                float(row["timed_ops_per_sec"])
            )

    results = {}

    for workload in WORKLOADS:
        pairs = sorted({
            pair for w, pair, version in groups
            if w == workload
        })

        ratios = []

        for pair in pairs:
            before = median(
                groups[(workload, pair, "baseline")]
            )
            after = median(
                groups[(workload, pair, "optimized")]
            )

            ratios.append(after / before)

        assert len(ratios) == 6

        results[workload] = (
            median(ratios),
            min(ratios),
            max(ratios),
        )

    return results


def main():
    experiments = [
        (
            "paired-validation.csv",
            "A | Historical-ID copying eliminated",
        ),
        (
            "active-state-paired.csv",
            "B | Two-phase exchange execution",
        ),
    ]

    plt.rcParams.update({
        "font.size": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
    })

    fig, axes = plt.subplots(
        1, 2,
        figsize=(13, 5.5),
        sharey=True,
    )

    for ax, (filename, title) in zip(
        axes, experiments
    ):
        results = paired_speedups(filename)

        for i, workload in enumerate(WORKLOADS):
            value, low, high = results[workload]

            ax.errorbar(
                value,
                i,
                xerr=[
                    [value - low],
                    [high - value],
                ],
                fmt="o",
                markersize=8,
                capsize=5,
                color="#2563eb",
            )

            ax.annotate(
                f"{value:.2f}x",
                (value, i),
                xytext=(0, 12),
                textcoords="offset points",
                ha="center",
                fontweight="bold",
            )

            print(
                title, workload,
                f"{value:.2f}x",
                f"[{low:.2f}, {high:.2f}]"
            )

        ax.axvline(
            1,
            linestyle="--",
            color="#94a3b8",
        )

        ax.set_xscale("log")
        ax.set_xlim(0.8, 650)
        ax.set_yticks(range(4), LABELS)
        ax.set_ylim(3.5, -0.5)
        ax.set_title(title, fontweight="bold")
        ax.set_xlabel("Median paired speedup (log scale)")
        ax.grid(axis="x", alpha=0.18)

    fig.suptitle(
        "MarketMind | Native transaction optimization",
        fontsize=17,
        fontweight="bold",
    )

    fig.text(
        0.5, 0.025,
        "Six alternating-order benchmark pairs per comparison. "
        "Error bars show observed ranges, not confidence intervals. "
        "Synthetic event-step workloads.",
        ha="center",
        fontsize=9,
    )

    fig.tight_layout(rect=[0, 0.07, 1, 0.92])

    OUTPUT.mkdir(parents=True, exist_ok=True)

    for extension in ("png", "svg"):
        path = OUTPUT / f"performance-speedups.{extension}"

        fig.savefig(
            path,
            dpi=300,
            bbox_inches="tight",
        )

        if extension == "svg":
            content = path.read_text()
            path.write_text(
                "\n".join(
                    line.rstrip(" \t")
                    for line in content.splitlines()
                ) + "\n"
            )

        print("Saved:", path.relative_to(ROOT))

    plt.close(fig)


if __name__ == "__main__":
    main()
