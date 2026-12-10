"""Enrich recorded SEC metadata using original Form 4 documents."""

import argparse
import os
import time

from collections import Counter

from marketmind.data.journal import EventJournal
from marketmind.data.ownership import enrich_filing


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--database",
        default="artifacts/market-data/events.sqlite",
    )

    parser.add_argument("--cik", type=int, default=320193)
    parser.add_argument("--limit", type=int, default=5)

    args = parser.parse_args()

    if not 1 <= args.limit <= 20:
        parser.error("Limit must be between 1 and 20")

    if not 0 < args.cik <= 9_999_999_999:
        parser.error("Invalid CIK")

    agent = os.environ.get("SEC_USER_AGENT") or input(
        "SEC user agent (project name and contact email): "
    )

    instrument = f"CIK:{args.cik:010d}"

    with EventJournal(args.database) as journal:
        rows = journal.as_of(time.time_ns(), instrument)

        filings = [
            row for row in rows
            if row["kind"] in {"filing:4", "filing:4/A"}
        ]

        filings.sort(
            key=lambda row: row["source_ns"],
            reverse=True,
        )

        existing = {
            row["payload"]["accession"]
            for row in rows
            if row["kind"] == "ownership_disclosure"
        }

        selected = []

        for filing in filings:
            accession = filing["payload"]["accessionNumber"]

            if accession not in existing:
                selected.append(filing)
                existing.add(accession)

            if len(selected) >= args.limit:
                break

        events = []
        categories = Counter()

        for row in selected:
            event = enrich_filing(row, agent)

            transactions = event.payload["transactions"]

            events.append(event)

            categories.update(
                tx["category"] for tx in transactions
            )

            print(
                event.payload["accession"],
                event.payload["issuer"]["symbol"],
                f"{len(transactions)} non-derivative rows",
                flush=True,
            )

            # Sequential requests, deliberately rate-limited.
            time.sleep(0.5)

        inserted = journal.append(events)

        print("\n=== OWNERSHIP INTELLIGENCE ===")
        print(f"Documents parsed: {len(events)}")
        print(f"New disclosures: {inserted}")
        print(f"Transaction rows: {sum(categories.values())}")
        print(f"Total journal records: {journal.count()}")

        for category, count in sorted(categories.items()):
            print(f"{category:35} {count}")

        print("\nPublic disclosures only.")
        print("No inference of illegal activity or trading advice.")


if __name__ == "__main__":
    main()
