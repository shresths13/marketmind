"""Collect public disclosures or authenticated stock observations."""

import argparse
import getpass
import os
import time

from marketmind.data.journal import EventJournal
from marketmind.data.providers import (
    fetch_latest_trades,
    fetch_sec_filings,
)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--database",
        default="artifacts/market-data/events.sqlite",
    )

    commands = parser.add_subparsers(
        dest="command",
        required=True,
    )

    sec = commands.add_parser("sec")
    sec.add_argument("--cik", type=int, required=True)
    sec.add_argument("--limit", type=int, default=20)

    stocks = commands.add_parser("stocks")
    stocks.add_argument("symbols", nargs="+")

    args = parser.parse_args()

    if args.command == "sec":
        agent = os.environ.get("SEC_USER_AGENT")

        if not agent:
            agent = input(
                "SEC user agent (project name and contact email): "
            )

        events = fetch_sec_filings(
            args.cik, agent, args.limit
        )

    else:
        key = os.environ.get("APCA_API_KEY_ID")

        secret = os.environ.get("APCA_API_SECRET_KEY")

        if not key:
            key = getpass.getpass("Alpaca API key: ")

        if not secret:
            secret = getpass.getpass("Alpaca API secret: ")

        events = fetch_latest_trades(
            args.symbols, key, secret
        )

    with EventJournal(args.database) as journal:
        inserted = journal.append(events)

        print(f"Provider observations: {len(events)}")
        print(f"New journal records:   {inserted}")
        print(f"Total journal records: {journal.count()}")

        print("\nLatest eligible observations:")

        for row in journal.as_of(time.time_ns())[-10:]:
            print(
                row["source"],
                row["instrument"],
                row["kind"],
                row["source_time"],
            )


if __name__ == "__main__":
    main()
