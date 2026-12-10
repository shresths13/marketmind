"""Build research features from a verified split-adjusted dataset."""

import argparse
import hashlib
import json

from pathlib import Path

import exchange_calendars as xcals

from marketmind.data.historical import verify_dataset
from marketmind.data.journal import (
    canonical_json,
    timestamp_ns,
)

from marketmind.research.features import (
    build_rows,
    expected_sessions,
    market_date,
    FEATURE_NAMES,
)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dataset",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    dataset = json.loads(args.dataset.read_text())

    verify_dataset(dataset)

    request = dataset["request"]

    if request["adjustment"] != "split":
        raise ValueError(
            "Split-adjusted dataset required"
        )

    if request["timeframe"] != "1Day":
        raise ValueError("Daily bars required")

    if request["feed"] != "iex":
        raise ValueError("Unexpected market feed")

    start = market_date(
        timestamp_ns(request["start"])
    )

    end = market_date(
        timestamp_ns(request["end"])
    )

    sessions = expected_sessions(start, end)

    rows, coverage = build_rows(
        dataset["records"], sessions
    )

    if not rows:
        raise ValueError("No eligible feature windows")

    output = {
        "schema_version": 1,
        "source_sha256": dataset["content_sha256"],
        "calendar": "XNYS",
        "calendar_version": xcals.__version__,
        "feature_names": list(FEATURE_NAMES),
        "lookback_sessions": 20,
        "forecast_horizon_sessions": 5,
        "availability_model": (
            "retrospective_completed_daily_bars"
        ),
        "coverage": coverage,
        "records": rows,
    }

    digest = hashlib.sha256(
        canonical_json(output).encode("utf-8")
    ).hexdigest()

    output["content_sha256"] = digest

    target = Path(
        "artifacts/market-data"
    ) / f"features-{digest[:16]}.json"

    target.parent.mkdir(
        parents=True, exist_ok=True
    )

    target.write_text(
        canonical_json(output) + "\n",
        encoding="utf-8",
    )

    print("\n=== QUANTITATIVE FEATURE REPORT ===")

    print(f"Expected sessions: {len(sessions)}")
    print(f"Source bars: {len(dataset['records']):,}")
    print(f"Feature rows: {len(rows):,}")
    print(f"Features per row: {len(FEATURE_NAMES)}")
    print("Forecast horizon: 5 trading sessions")

    for symbol, info in coverage.items():
        print(
            f"{symbol}: "
            f"{info['feature_rows']} rows | "
            f"{len(info['missing_sessions'])} missing sessions | "
            f"{info['skipped_windows']} skipped windows"
        )

        if info["missing_sessions"]:
            print(
                "  Missing:",
                ", ".join(info["missing_sessions"]),
            )

    print(f"\nFirst feature date: {rows[0]['feature_date']}")
    print(f"Last feature date: {rows[-1]['feature_date']}")
    print(f"Dataset SHA-256: {digest}")
    print(f"Saved locally: {target}")
    print("Retrospective research dataset; not live signals.")


if __name__ == "__main__":
    main()
