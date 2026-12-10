"""Download historical data without exposing credentials."""

import argparse
import getpass
import os

from marketmind.data.historical import (
    download_bars,
    save_dataset,
)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--symbols",
        nargs="+",
        default=["AAPL", "NVDA", "MSFT", "TSLA", "SPY"],
    )

    parser.add_argument(
        "--start",
        default="2024-01-01T00:00:00Z",
    )

    parser.add_argument(
        "--end",
        default="2026-12-09T23:59:59Z",
    )

    parser.add_argument(
        "--timeframe",
        choices=("1Day", "5Min", "1Min"),
        default="1Day",
    )

    parser.add_argument(
        "--max-pages",
        type=int,
        default=100,
    )

    parser.add_argument(
        "--adjustment",
        choices=("raw", "split"),
        default="raw",
    )

    args = parser.parse_args()

    key = os.environ.get("APCA_API_KEY_ID") or (
        getpass.getpass("Alpaca API key: ")
    )

    secret = os.environ.get("APCA_API_SECRET_KEY") or (
        getpass.getpass("Alpaca API secret: ")
    )

    dataset = download_bars(
        args.symbols,
        args.start,
        args.end,
        key,
        secret,
        timeframe=args.timeframe,
        adjustment=args.adjustment,
        max_pages=args.max_pages,
    )

    path = save_dataset(
        dataset,
        "artifacts/market-data",
    )

    print("\n=== HISTORICAL DATASET REPORT ===")

    print("Provider: Alpaca IEX")
    print(f"Timeframe: {args.timeframe}")
    print(f"Records: {len(dataset['records']):,}")

    collection = dataset["collection"]

    print(f"API pages: {collection['pages']}")
    print(f"Duplicates: {collection['duplicates']}")

    for symbol, count in collection["counts"].items():
        print(f"{symbol}: {count:,} bars")

    print(f"SHA-256: {dataset['content_sha256']}")
    print(f"Saved locally: {path}")

    print("\nHistorical backfill, not live observation.")
    print(f"Price adjustment: {args.adjustment}")


if __name__ == "__main__":
    main()
