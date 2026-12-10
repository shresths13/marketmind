"""Calendar-aware historical volatility research features."""

import math

from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

import exchange_calendars as xcals

from marketmind.data.historical import validate_bar
from marketmind.data.journal import timestamp_ns


NY = ZoneInfo("America/New_York")

LOOKBACK = 20
HORIZON = 5

FEATURE_NAMES = (
    "return_1d",
    "momentum_5d",
    "momentum_20d",
    "volatility_5d",
    "volatility_20d",
    "intraday_range",
    "overnight_gap",
)


def market_date(ns):
    return datetime.fromtimestamp(
        ns // 1_000_000_000,
        tz=NY,
    ).date().isoformat()


def expected_sessions(start, end):
    calendar = xcals.get_calendar("XNYS")

    return [
        session.date().isoformat()
        for session in calendar.sessions_in_range(
            start, end
        )
    ]


def rms(values):
    if not values:
        raise ValueError("Empty volatility window")

    return math.sqrt(
        math.fsum(value * value for value in values)
        / len(values)
    )


def log_return(current, previous):
    return math.log(current / previous)


def build_rows(records, sessions):
    sessions = list(sessions)

    if not sessions or sessions != sorted(set(sessions)):
        raise ValueError("Invalid session calendar")

    expected = set(sessions)
    instruments = defaultdict(dict)

    for record in records:
        bar = validate_bar(record["bar"])

        ns = timestamp_ns(bar["t"])

        if ns != record["timestamp_ns"]:
            raise ValueError("Bar timestamp mismatch")

        day = market_date(ns)
        symbol = record["symbol"]

        if day not in expected:
            raise ValueError(
                f"Unexpected trading date: {symbol} {day}"
            )

        if day in instruments[symbol]:
            raise ValueError("Duplicate daily bar")

        instruments[symbol][day] = {
            name: float(bar[name])
            for name in ("o", "h", "l", "c")
        }

    rows = []
    coverage = {}

    for symbol, bars in sorted(instruments.items()):
        missing = [
            day for day in sessions
            if day not in bars
        ]

        skipped = 0
        produced = 0

        for i in range(
            LOOKBACK, len(sessions) - HORIZON
        ):
            past_dates = sessions[i - LOOKBACK:i + 1]

            future_dates = sessions[
                i + 1:i + HORIZON + 1
            ]

            if any(
                day not in bars
                for day in past_dates + future_dates
            ):
                skipped += 1
                continue

            past = [
                bars[day] for day in past_dates
            ]

            closes = [bar["c"] for bar in past]

            returns = [
                log_return(closes[j], closes[j - 1])
                for j in range(1, len(closes))
            ]

            current = past[-1]
            previous = past[-2]

            features = {
                "return_1d": returns[-1],
                "momentum_5d": log_return(
                    closes[-1], closes[-6]
                ),
                "momentum_20d": log_return(
                    closes[-1], closes[0]
                ),
                "volatility_5d": rms(returns[-5:]),
                "volatility_20d": rms(returns),
                "intraday_range": log_return(
                    current["h"], current["l"]
                ),
                "overnight_gap": log_return(
                    current["o"], previous["c"]
                ),
            }

            future_closes = [closes[-1]] + [
                bars[day]["c"]
                for day in future_dates
            ]

            future_returns = [
                log_return(
                    future_closes[j],
                    future_closes[j - 1],
                )
                for j in range(1, len(future_closes))
            ]

            rows.append({
                "symbol": symbol,
                "feature_date": sessions[i],
                "feature_start": past_dates[0],
                "label_start": future_dates[0],
                "label_end": future_dates[-1],
                "features": features,
                "target_volatility_5d": rms(
                    future_returns
                ),
            })

            produced += 1

        coverage[symbol] = {
            "expected_sessions": len(sessions),
            "observed_sessions": len(bars),
            "missing_sessions": missing,
            "skipped_windows": skipped,
            "feature_rows": produced,
        }

    rows.sort(
        key=lambda row: (
            row["feature_date"],
            row["symbol"],
        )
    )

    return rows, coverage
