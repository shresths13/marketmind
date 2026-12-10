"""Historically driven execution stress testing."""

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_EVEN
from statistics import mean

import exchange_calendars as xcals

from marketmind.data.historical import (
    validate_bar,
    verify_dataset,
)
from marketmind.data.journal import timestamp_ns
from marketmind.research.features import market_date

from .execution import MarketTick
from .qlearning import (
    immediate,
    passive_first,
    run_policy,
)
from .counterfactual import audit_episode
from .risk_policy import summarize_costs


MINUTE = 60_000_000_000
HORIZON = 8

REGIMES = {
    "abundant": {
        "spread": (1,) * HORIZON,
        "flow": (4,) * HORIZON,
    },
    "scarce": {
        "spread": (4,) * HORIZON,
        "flow": (0,) * HORIZON,
    },
    "variable": {
        "spread": (2, 4, 1, 2, 4, 2, 1, 4),
        "flow": (2, 0, 3, 1, 4, 0, 2, 3),
    },
}


def session_bounds(start, end):
    calendar = xcals.get_calendar("XNYS")

    return {
        session.date().isoformat(): (
            int(calendar.session_open(session).value),
            int(calendar.session_close(session).value),
        )
        for session in calendar.sessions_in_range(
            start, end
        )
    }


def extract_windows(records, bounds):
    grouped = defaultdict(dict)
    symbols = set()

    for row in records:
        bar = validate_bar(row["bar"])
        ns = timestamp_ns(bar["t"])

        if ns != row["timestamp_ns"]:
            raise ValueError("Timestamp mismatch")

        symbol = row["symbol"]
        symbols.add(symbol)

        day = market_date(ns)

        if day not in bounds:
            continue

        start, end = bounds[day]

        if not start <= ns < end:
            continue

        if (ns - start) % MINUTE:
            raise ValueError("Unaligned minute bar")

        group = grouped[(symbol, day)]

        if ns in group:
            raise ValueError("Duplicate minute bar")

        group[ns] = Decimal(str(bar["c"]))

    windows = []
    skipped = 0

    for symbol in sorted(symbols):
        for day, (start, end) in sorted(bounds.items()):
            bars = grouped[(symbol, day)]

            for first in range(
                start,
                end - HORIZON * MINUTE + 1,
                HORIZON * MINUTE,
            ):
                timestamps = [
                    first + i * MINUTE
                    for i in range(HORIZON)
                ]

                if any(t not in bars for t in timestamps):
                    skipped += 1
                    continue

                windows.append({
                    "symbol": symbol,
                    "session": day,
                    "first_bar_ns": first,
                    "closes": tuple(
                        bars[t] for t in timestamps
                    ),
                })

    return windows, skipped


def normalized_prices(closes):
    if len(closes) != HORIZON:
        raise ValueError("Unexpected episode length")

    closes = tuple(Decimal(str(c)) for c in closes)

    if any(
        not c.is_finite() or c <= 0
        for c in closes
    ):
        raise ValueError("Invalid reference price")

    initial = closes[0]

    result = tuple(
        int(
            (Decimal(10000) * c / initial)
            .quantize(
                Decimal("1"),
                rounding=ROUND_HALF_EVEN,
            )
        )
        for c in closes
    )

    if any(not 4 < p <= 100000 for p in result):
        raise ValueError("Price outside simulator range")

    return result


def build_tape(window, regime):
    configuration = REGIMES[regime]

    return tuple(
        MarketTick(price, spread, flow)
        for price, spread, flow in zip(
            normalized_prices(window["closes"]),
            configuration["spread"],
            configuration["flow"],
        )
    )


def replay_dataset(dataset, policy):
    verify_dataset(dataset)

    request = dataset["request"]

    if (
        request["timeframe"] != "1Min"
        or request["feed"] != "iex"
        or request["adjustment"] != "raw"
    ):
        raise ValueError("Unexpected historical data source")

    bounds = session_bounds(
        market_date(timestamp_ns(request["start"])),
        market_date(timestamp_ns(request["end"])),
    )

    windows, skipped = extract_windows(
        dataset["records"], bounds
    )

    if not windows:
        raise ValueError("No complete historical windows")

    policies = {
        "q_learning": policy,
        "passive_first": passive_first,
        "immediate": immediate,
    }

    grouped_costs = defaultdict(
        lambda: defaultdict(list)
    )

    worst = None
    worst_tape = None

    for window in windows:
        for regime in REGIMES:
            tape = build_tape(window, regime)

            costs = {}

            for name, candidate in policies.items():
                result = run_policy(tape, candidate)

                if result["filled"] != 12:
                    raise RuntimeError(
                        "Incomplete execution"
                    )

                costs[name] = result["shortfall"]

            for group in (
                "overall",
                f"regime:{regime}",
                f"symbol:{window['symbol']}",
            ):
                for name, cost in costs.items():
                    grouped_costs[group][name].append(
                        cost
                    )

            gap = (
                costs["q_learning"]
                - costs["passive_first"]
            )

            if worst is None or gap > worst["gap"]:
                worst = {
                    "symbol": window["symbol"],
                    "session": window["session"],
                    "first_bar_ns": window["first_bar_ns"],
                    "regime": regime,
                    "gap": gap,
                    "costs": costs,
                }

                worst_tape = tape

    summaries = {}

    for group, policies_costs in sorted(
        grouped_costs.items()
    ):
        summaries[group] = {
            name: summarize_costs(costs)
            for name, costs in policies_costs.items()
        }

        learned = policies_costs["q_learning"]
        baseline = policies_costs["passive_first"]

        summaries[group]["paired"] = {
            "mean_excess_cost": mean(
                a - b for a, b in zip(
                    learned, baseline
                )
            ),
            "q_learning_win_fraction": mean(
                a < b for a, b in zip(
                    learned, baseline
                )
            ),
        }

    worst["counterfactual_audit"] = audit_episode(
        worst_tape, policy
    )

    if abs(
        worst["counterfactual_audit"][
            "excess_cost_vs_passive_ticks"
        ] - worst["gap"]
    ) > 1e-9:
        raise RuntimeError("Worst failure replay mismatch")

    return {
        "source_sha256": dataset["content_sha256"],
        "source_bars": len(dataset["records"]),
        "historical_windows": len(windows),
        "skipped_windows": skipped,
        "liquidity_regimes": list(REGIMES),
        "scenario_count": len(windows) * len(REGIMES),
        "policy_evaluations": (
            len(windows) * len(REGIMES) * len(policies)
        ),
        "summaries": summaries,
        "worst_episode": worst,
        "market_type": "historical_price_synthetic_liquidity",
        "price_unit": "one_basis_point_of_arrival_price",
    }
