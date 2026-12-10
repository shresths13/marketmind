"""Generate the MarketMind system architecture diagram."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research/figures"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "svg.hashsalt": "marketmind-architecture",
})

fig, ax = plt.subplots(figsize=(16, 10))
fig.patch.set_facecolor("#0b1220")
ax.set_facecolor("#0b1220")
ax.set_xlim(0, 16)
ax.set_ylim(0, 10)
ax.axis("off")

WHITE = "#f1f5f9"
MUTED = "#94a3b8"
BLUE = "#60a5fa"
TEAL = "#2dd4bf"
PURPLE = "#a78bfa"


def node(x, y, w, h, title, lines, color):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.035,rounding_size=0.12",
        facecolor="#142033",
        edgecolor=color,
        linewidth=1.3,
        zorder=2,
    ))

    ax.text(
        x + 0.18, y + h - 0.32,
        title,
        color=color,
        fontsize=12,
        fontweight="bold",
        va="top",
        zorder=3,
    )

    ax.text(
        x + 0.18, y + h - 0.80,
        "\n".join(lines),
        fontsize=10,
        color=WHITE,
        va="top",
        linespacing=1.45,
        zorder=3,
    )


def arrow(x1, y1, x2, y2, color=MUTED):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(
            arrowstyle="-|>",
            color=color,
            linewidth=1.6,
            mutation_scale=14,
            shrinkA=2,
            shrinkB=2,
        ),
        zorder=1,
    )


ax.text(
    0.45, 9.52, "MARKETMIND",
    fontsize=31, fontweight="bold", color=WHITE,
)

ax.text(
    0.47, 9.08,
    "Financial AI reliability laboratory | System architecture",
    fontsize=13, color=MUTED,
)

ax.text(
    0.45, 8.45, "01 / FINANCIAL DATA & QUANTITATIVE RESEARCH",
    fontsize=11, fontweight="bold", color=BLUE,
)

xs = [0.45, 4.35, 8.25, 12.15]
w = 3.4
h = 1.7

node(xs[0], 6.45, w, h, "External data", [
    "Alpaca IEX market data",
    "Historical bars and quotes",
    "Public SEC disclosures",
], BLUE)

node(xs[1], 6.45, w, h, "Python ingestion", [
    "REST and WebSocket adapters",
    "Reconnect and deduplication",
    "Timestamp validation",
], BLUE)

node(xs[2], 6.45, w, h, "Research data layer", [
    "Point-in-time event journal",
    "Historical dataset provenance",
    "Quote calibration",
], BLUE)

node(xs[3], 6.45, w, h, "Volatility research", [
    "Calendar-aware price features",
    "Purged chronological splits",
    "ML and block bootstrap",
], BLUE)

for i in range(3):
    arrow(xs[i] + w, 7.30, xs[i+1], 7.30, BLUE)

ax.text(
    11.9, 7.60, "Bars",
    color=BLUE, fontsize=8, ha="center",
)

ax.text(
    0.45, 5.95, "02 / NATIVE SIMULATION & AI RELIABILITY",
    fontsize=11, fontweight="bold", color=TEAL,
)

node(xs[0], 3.85, w, h, "C++20 exchange", [
    "Price-time priority matching",
    "Atomic financial settlement",
    "Pre-trade capital controls",
], TEAL)

node(xs[1], 3.85, w, h, "Simulation runtime", [
    "Deterministic event scheduling",
    "Native state checkpoints",
    "Independent branch restoration",
], TEAL)

node(xs[2], 3.85, w, h, "Python bindings", [
    "pybind11 native interface",
    "Checkpointable environments",
    "Independent replay branches",
], TEAL)

node(xs[3], 3.85, w, h, "Execution research", [
    "Q-learning and fitted Q",
    "Evolutionary stress testing",
    "Counterfactual decision regret",
], TEAL)

for i in range(3):
    arrow(xs[i] + w, 4.70, xs[i+1], 4.70, TEAL)

ax.plot(
    [9.95, 9.95, 13.85],
    [6.45, 6.08, 6.08],
    color=BLUE, linewidth=1.4,
)

arrow(13.85, 6.08, 13.85, 5.55, BLUE)

ax.text(
    11.95, 6.19, "Historical price paths and quotes",
    color=BLUE, fontsize=8.5, ha="center",
)

ax.text(
    0.45, 3.30, "03 / INTERACTIVE RESEARCH & DEPLOYMENT",
    fontsize=11, fontweight="bold", color=PURPLE,
)

node(0.45, 1.10, 7.30, h, "Verification infrastructure", [
    "C++ and Python regression tests",
    "Differential validation and memory sanitizers",
    "Paired performance benchmarks and GitHub Actions",
], MUTED)

node(8.25, 1.10, 7.30, h, "Research interfaces", [
    "Streamlit Time Machine: rewind, intervene and compare",
    "Versioned FastAPI REST endpoints",
    "Non-root Docker services with HTTP smoke tests",
], PURPLE)

arrow(9.95, 3.85, 9.95, 2.80, PURPLE)
arrow(13.85, 3.85, 13.85, 2.80, PURPLE)

ax.text(
    0.45, 0.56,
    "Verified on macOS ARM64 and Linux x86-64 | "
    "Historical observations and simulated execution fills",
    color=MUTED, fontsize=10,
)

ax.text(
    0.45, 0.27,
    "Research system only. No real-money order routing "
    "or demonstrated trading profitability.",
    color=MUTED, fontsize=9,
)

fig.subplots_adjust(left=0, right=1, top=1, bottom=0)

OUT.mkdir(parents=True, exist_ok=True)

for ext in ("png", "svg"):
    path = OUT / f"system-architecture.{ext}"

    fig.savefig(
        path,
        dpi=300,
        facecolor=fig.get_facecolor(),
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
