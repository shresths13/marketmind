"""Empirical quote-driven financial AI stress testing."""

import hashlib

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_EVEN

from marketmind.data.journal import (
    canonical_json,
    timestamp_ns,
)

from .execution import MarketTick
from .historical_replay import REGIMES
from .qlearning import (
    passive_first,
    immediate,
    run_policy,
)
from .risk_policy import (
    summarize_costs,
    paired_comparison,
)
from .counterfactual import audit_episode


MINUTE = 60_000_000_000
HORIZON = 8
TRAINING_SPREADS = {1, 2, 4}


def verify_calibration(dataset):
    payload = dict(dataset)
    expected = payload.pop("content_sha256")

    actual = hashlib.sha256(
        canonical_json(payload).encode("utf-8")
    ).hexdigest()

    if expected != actual:
        raise ValueError("Quote calibration integrity mismatch")

    return True


def quote_windows(samples):
    groups = defaultdict(dict)

    for row in samples:
        symbol = row["symbol"]
        day = row["session"]
        decision = row["decision_ns"]

        start = timestamp_ns(day + "T13:30:00Z")

        if not (
            start < decision <= start + 60 * MINUTE
            and (decision - start) % MINUTE == 0
        ):
            raise ValueError("Unexpected decision timestamp")

        group = groups[(symbol, day)]

        if decision in group:
            raise ValueError("Duplicate quote sample")

        if row["status"] == "valid":
            age = decision - row["quote_ns"]

            if not 0 < age <= 30_000_000_000:
                raise ValueError("Invalid quote freshness")

            if age != row["age_ns"]:
                raise ValueError("Quote age mismatch")

        group[decision] = row

    windows = []
    skipped = 0

    for (symbol, day), group in sorted(groups.items()):
        start = timestamp_ns(day + "T13:30:00Z")

        for offset in range(0, 53, HORIZON):
            decisions = [
                start + (offset + i + 1) * MINUTE
                for i in range(HORIZON)
            ]

            if any(
                t not in group
                or group[t]["status"] != "valid"
                for t in decisions
            ):
                skipped += 1
                continue

            windows.append({
                "symbol": symbol,
                "session": day,
                "first_decision_ns": decisions[0],
                "samples": [group[t] for t in decisions],
            })

    return windows, skipped


def quote_tape(samples, regime):
    if len(samples) != HORIZON:
        raise ValueError("Invalid quote window length")

    prices = []

    for row in samples:
        if row["status"] != "valid":
            raise ValueError("Invalid quote sample")

        bid = Decimal(str(row["bid"]))
        ask = Decimal(str(row["ask"]))

        if (
            not bid.is_finite()
            or not ask.is_finite()
            or not 0 < bid < ask
        ):
            raise ValueError("Invalid quote prices")

        prices.append((bid, ask))

    initial = sum(prices[0]) / Decimal(2)
    scale = Decimal(10000) / initial

    def rounded(value):
        return int(value.quantize(
            Decimal("1"),
            rounding=ROUND_HALF_EVEN,
        ))

    tape = []

    for (bid, ask), flow in zip(
        prices, REGIMES[regime]["flow"]
    ):
        reference = rounded(
            (bid + ask) / 2 * scale
        )

        half_spread = max(
            1,
            rounded((ask - bid) / 2 * scale),
        )

        if not (
            1 <= half_spread <= 1000
            and half_spread < reference <= 100000
        ):
            raise ValueError("Quote outside simulator range")

        tape.append(MarketTick(
            reference, half_spread, flow
        ))

    return tuple(tape)


def guarded_action(agent, state):
    action = agent.choose(state)

    if (state, action) not in agent.values:
        return passive_first(state)

    return action


def evaluate_quotes(dataset, agent):
    verify_calibration(dataset)

    samples = dataset["samples"]

    windows, skipped = quote_windows(samples)

    if not windows:
        raise ValueError("No eligible quote windows")

    grouped = defaultdict(
        lambda: defaultdict(list)
    )

    counts = defaultdict(int)

    worst = None
    worst_tape = None

    for window in windows:
        for regime in REGIMES:
            tape = quote_tape(
                window["samples"], regime
            )

            def original(state):
                action = agent.choose(state)

                counts["q_decisions"] += 1

                if (state, action) not in agent.values:
                    counts["unseen_q_actions"] += 1

                return action

            def guarded(state):
                chosen = agent.choose(state)
                action = guarded_action(agent, state)

                counts["guarded_decisions"] += 1

                if (state, chosen) not in agent.values:
                    counts["guard_fallbacks"] += 1

                if action != chosen:
                    counts["guard_action_changes"] += 1

                return action

            policies = {
                "q_learning": original,
                "guarded_q": guarded,
                "passive_first": passive_first,
                "immediate": immediate,
            }

            costs = {}

            for name, policy in policies.items():
                result = run_policy(tape, policy)

                if result["filled"] != 12:
                    raise RuntimeError("Incomplete execution")

                costs[name] = result["shortfall"]

            outside_training = any(
                tick.half_spread not in TRAINING_SPREADS
                for tick in tape
            )

            extreme = any(
                tick.half_spread > 100
                for tick in tape
            )

            groups = (
                "overall",
                f"symbol:{window['symbol']}",
                f"liquidity:{regime}",
                (
                    "outside_training_spreads"
                    if outside_training
                    else "training_spreads"
                ),
                (
                    "extreme_spread"
                    if extreme
                    else "legacy_spread_range"
                ),
            )

            for group in groups:
                for name, cost in costs.items():
                    grouped[group][name].append(cost)

            gap = (
                costs["q_learning"]
                - costs["passive_first"]
            )

            if worst is None or gap > worst["excess_cost"]:
                worst = {
                    "symbol": window["symbol"],
                    "session": window["session"],
                    "first_decision_ns": (
                        window["first_decision_ns"]
                    ),
                    "liquidity": regime,
                    "costs": costs,
                    "excess_cost": gap,
                }

                worst_tape = tape

    summaries = {}

    for group, values in sorted(grouped.items()):
        summaries[group] = {
            "policies": {
                name: summarize_costs(costs)
                for name, costs in values.items()
            },
            "guarded_vs_original": paired_comparison(
                values["guarded_q"],
                values["q_learning"],
            ),
            "guarded_vs_passive": paired_comparison(
                values["guarded_q"],
                values["passive_first"],
            ),
        }

    worst["audit"] = audit_episode(
        worst_tape, agent.choose
    )

    if abs(
        worst["audit"]["excess_cost_vs_passive_ticks"]
        - worst["excess_cost"]
    ) > 1e-9:
        raise RuntimeError("Worst failure replay mismatch")

    return {
        "source_sha256": dataset["content_sha256"],
        "historical_quote_count": dataset["quote_count"],
        "quote_samples": len(samples),
        "historical_windows": len(windows),
        "skipped_windows": skipped,
        "scenarios": len(windows) * len(REGIMES),
        "policy_evaluations": (
            len(windows) * len(REGIMES) * 4
        ),
        "decision_counts": dict(counts),
        "summaries": summaries,
        "worst_episode": worst,
        "market_type": "historical_quotes_synthetic_fills",
        "unit": "basis_points_of_arrival_midpoint",
    }
