"""Collect an explicitly bounded stock market stream."""

import argparse
import getpass
import os

from marketmind.data.journal import EventJournal

from marketmind.data.streaming import (
    collect_stream,
    normalize_symbols,
)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--feed",
        choices=("test", "iex"),
        default="test",
    )

    parser.add_argument(
        "--seconds",
        type=int,
        default=30,
    )

    parser.add_argument(
        "--symbols",
        nargs="+",
    )

    args = parser.parse_args()

    symbols = args.symbols or (
        ["FAKEPACA"]
        if args.feed == "test"
        else ["AAPL", "NVDA", "MSFT", "TSLA", "SPY"]
    )

    normalize_symbols(args.feed, symbols)

    if not 1 <= args.seconds <= 3600:
        parser.error("Duration must be 1 to 3600 seconds")

    key = os.environ.get("APCA_API_KEY_ID") or (
        getpass.getpass("Alpaca API key: ")
    )

    secret = os.environ.get("APCA_API_SECRET_KEY") or (
        getpass.getpass("Alpaca API secret: ")
    )

    database = (
        "artifacts/market-data/test-stream.sqlite"
        if args.feed == "test"
        else "artifacts/market-data/events.sqlite"
    )

    with EventJournal(database) as journal:
        stats = collect_stream(
            journal,
            args.feed,
            symbols,
            key,
            secret,
            duration=args.seconds,
            emit=lambda message: print(
                message, flush=True
            ),
        )

        print("\n=== STREAMING SESSION REPORT ===")
        print(f"Feed: {args.feed}")
        print(f"Successful subscriptions: {stats.subscriptions}")
        print(f"Reconnects: {stats.reconnects}")
        print(f"Data frames: {stats.frames}")
        print(f"Observations: {stats.observations}")
        print(f"New records: {stats.inserted}")
        print(f"Duplicates: {stats.duplicates}")
        print(f"Receive timeouts: {stats.receive_timeouts}")
        print(f"Ignored messages: {stats.ignored_messages}")
        print(f"Journal records: {journal.count()}")

        if stats.maximum_source_age_ms is not None:
            print(
                "Maximum source-to-observation age: "
                f"{stats.maximum_source_age_ms:.3f} ms"
            )

        for symbol, count in sorted(stats.by_symbol.items()):
            print(f"{symbol}: {count} observations")

        if args.feed == "test":
            print("Synthetic test feed; not real stock prices.")

            if not stats.observations:
                raise RuntimeError(
                    "Test stream produced no market observations"
                )

        elif not stats.observations:
            print("Connected, but no market data arrived.")

        print(f"Database: {database}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped. Committed records retained.")
