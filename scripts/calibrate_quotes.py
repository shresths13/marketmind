"""Measure historical IEX quote coverage and spreads."""

import getpass
import hashlib
import json
import os

from collections import Counter
from pathlib import Path

import numpy as np

from marketmind.data.journal import (
    canonical_json,
    timestamp_ns,
)

from marketmind.data.quotes import (
    MINUTE,
    SECOND,
    download_quotes,
    sample_quotes,
)


SYMBOLS = ("AAPL", "NVDA", "SPY")

DATES = (
    "2025-04-01",
    "2025-04-09",
    "2025-04-11",
)


def save_local(directory, prefix, content):
    digest = hashlib.sha256(
        canonical_json(content).encode("utf-8")
    ).hexdigest()

    output = {
        **content,
        "content_sha256": digest,
    }

    path = directory / f"{prefix}-{digest[:16]}.json"

    path.write_text(
        canonical_json(output) + "\n",
        encoding="utf-8",
    )

    return path, digest


def describe(samples):
    valid = [
        row for row in samples
        if row["status"] == "valid"
    ]

    statuses = Counter(
        row["status"] for row in samples
    )

    result = {
        "samples": len(samples),
        "statuses": dict(statuses),
        "coverage": len(valid) / len(samples),
    }

    if valid:
        spreads = [
            row["spread_bp"] for row in valid
        ]

        ages = [
            row["age_ns"] / SECOND
            for row in valid
        ]

        for name, values in (
            ("spread_bp", spreads),
            ("age_seconds", ages),
        ):
            result[name] = {
                "median": float(np.median(values)),
                "p95": float(np.quantile(values, 0.95)),
                "maximum": float(max(values)),
            }

    return result


def main():
    key = (
        os.environ.get("APCA_API_KEY_ID")
        or getpass.getpass("Alpaca API key: ")
    )

    secret = (
        os.environ.get("APCA_API_SECRET_KEY")
        or getpass.getpass("Alpaca API secret: ")
    )

    directory = Path("artifacts/market-data")
    directory.mkdir(parents=True, exist_ok=True)

    all_samples = []
    sources = []

    total_quotes = 0
    total_pages = 0

    for day in DATES:
        start = day + "T13:30:00Z"
        end = day + "T14:30:00Z"

        print(
            f"Collecting IEX quotes: {day}",
            flush=True,
        )

        dataset = download_quotes(
            SYMBOLS, start, end, key, secret
        )

        path, digest = save_local(
            directory, "quotes", dataset
        )

        sources.append({
            "date": day,
            "source_sha256": digest,
        })

        total_pages += dataset["pages"]

        first = timestamp_ns(start)

        cutoffs = [
            first + i * MINUTE
            for i in range(1, 61)
        ]

        for symbol, quotes in dataset["quotes"].items():
            total_quotes += len(quotes)

            samples = sample_quotes(
                quotes, cutoffs
            )

            for sample in samples:
                sample["symbol"] = symbol
                sample["session"] = day

            all_samples.extend(samples)

            stats = describe(samples)

            print(
                f"{symbol:5} | "
                f"Quotes: {len(quotes):8,} | "
                f"Coverage: {stats['coverage']:.2%}"
            )

        print("Saved locally:", path)

    if not any(
        row["status"] == "valid"
        for row in all_samples
    ):
        raise RuntimeError("No usable quotes collected")

    report = {
        "market_type": "historical_iex_quotes",
        "sources": sources,
        "quote_count": total_quotes,
        "api_pages": total_pages,
        "sampling": "strictly_prior_minute_cutoff",
        "maximum_age_seconds": 30,
        "overall": describe(all_samples),
        "by_symbol": {
            symbol: describe([
                row for row in all_samples
                if row["symbol"] == symbol
            ])
            for symbol in SYMBOLS
        },
        "samples": all_samples,
    }

    path, digest = save_local(
        directory, "quote-calibration", report
    )

    print("\n=== EMPIRICAL QUOTE CALIBRATION ===")

    print("Historical quotes:", f"{total_quotes:,}")
    print("API pages:", total_pages)
    print("Decision timestamps:", len(all_samples))

    print("\n=== QUOTE COVERAGE ===")

    print(json.dumps(
        report["overall"], indent=2
    ))

    print("\n=== SPREADS BY INSTRUMENT ===")

    for symbol, stats in report["by_symbol"].items():
        print(symbol, json.dumps(stats))

    print("\nDataset SHA-256:", digest)
    print("Saved locally:", path)

    print("Quotes are historical IEX observations.")
    print("Displayed sizes are not fill probabilities.")
    print("No real market orders were placed.")


if __name__ == "__main__":
    main()
