import tempfile
import unittest

from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from marketmind.data.journal import (
    EventJournal,
    FinancialEvent,
    timestamp_ns,
)

from marketmind.data.providers import (
    fetch_latest_trades,
    fetch_sec_filings,
    parse_alpaca_trades,
    parse_sec_filings,
)


T = "2025-01-02T15:30:00.123456789Z"
NS = timestamp_ns(T)


def sample(observed_ns=NS + 100):
    return FinancialEvent(
        "test",
        "AAPL",
        "trade",
        T,
        observed_ns,
        {"price": "185.1234", "size": 10},
    )


class JournalTests(unittest.TestCase):
    def test_nanosecond_precision(self):
        self.assertEqual(NS % 1_000_000_000, 123456789)

        self.assertEqual(
            timestamp_ns("2025-01-02T10:30:00.123456789-05:00"),
            NS,
        )

        with self.assertRaises(ValueError):
            timestamp_ns("2025-01-02T15:30:00")

    def test_information_firewall(self):
        with EventJournal(":memory:") as journal:
            journal.append([sample()])

            self.assertEqual(journal.as_of(NS + 99), [])
            self.assertEqual(len(journal.as_of(NS + 100)), 1)

    def test_deduplication_preserves_observation(self):
        with EventJournal(":memory:") as journal:
            self.assertEqual(journal.append([sample()]), 1)

            self.assertEqual(
                journal.append([sample(NS + 500)]), 0
            )

            self.assertEqual(
                journal.append([sample(NS + 10)]), 0
            )

            self.assertEqual(journal.as_of(NS + 99), [])

            row = journal.as_of(NS + 100)[0]

            self.assertEqual(row["observed_ns"], NS + 100)
            self.assertEqual(journal.count(), 1)

    def test_atomic_batch_rejection(self):
        with EventJournal(":memory:") as journal:
            invalid = replace(
                sample(),
                source_time="invalid",
            )

            with self.assertRaises(ValueError):
                journal.append([sample(), invalid])

            self.assertEqual(journal.count(), 0)

    def test_future_source_timestamp(self):
        with EventJournal(":memory:") as journal:
            journal.append([sample(NS - 100)])

            self.assertEqual(journal.as_of(NS - 1), [])
            self.assertEqual(len(journal.as_of(NS)), 1)

    def test_out_of_order_arrival(self):
        with EventJournal(":memory:") as journal:
            journal.append([
                replace(sample(NS + 200), instrument="MSFT"),
                sample(NS + 100),
            ])

            result = journal.as_of(NS + 300)

            self.assertEqual(
                [row["instrument"] for row in result],
                ["AAPL", "MSFT"],
            )

            self.assertEqual(
                len(journal.as_of(NS + 300, "AAPL")), 1
            )

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "events.sqlite"

            with EventJournal(path) as journal:
                journal.append([sample()])

            with EventJournal(path) as journal:
                self.assertEqual(journal.count(), 1)

                event = journal.as_of(NS + 100)[0]

                self.assertEqual(
                    event["payload"]["price"], "185.1234"
                )


class ProviderTests(unittest.TestCase):
    def sec_fixture(self):
        return {
            "filings": {
                "recent": {
                    "form": ["4", "S-8"],
                    "accessionNumber": ["TEST-001", "TEST-002"],
                    "filingDate": ["2025-01-02"] * 2,
                    "reportDate": ["2024-12-30"] * 2,
                    "acceptanceDateTime": [T, T],
                    "primaryDocument": ["form4.xml", "s8.htm"],
                }
            }
        }

    def test_sec_metadata(self):
        events = parse_sec_filings(
            self.sec_fixture(),
            "0000320193",
            NS + 100,
        )

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].kind, "filing:4")
        self.assertEqual(events[0].source_time, T)

        self.assertEqual(
            events[0].payload["reportDate"],
            "2024-12-30",
        )

    def test_sec_array_validation(self):
        document = self.sec_fixture()

        document["filings"]["recent"]["form"].append("4")

        with self.assertRaises(ValueError):
            parse_sec_filings(
                document, "0000320193", NS + 100
            )

    @patch("marketmind.data.providers.fetch_json")
    def test_sec_request(self, fetch):
        fetch.return_value = self.sec_fixture(), NS + 100

        events = fetch_sec_filings(
            320193, "Research contact@example.com"
        )

        self.assertEqual(len(events), 1)

        url, headers = fetch.call_args.args

        self.assertEqual(
            url,
            "https://data.sec.gov/submissions/"
            "CIK0000320193.json",
        )

        self.assertIn("User-Agent", headers)

    def test_stock_trade_parsing(self):
        events = parse_alpaca_trades(
            {"trades": {
                "AAPL": {
                    "t": T,
                    "p": "185.1234",
                    "s": 10,
                    "i": 123,
                }
            }},
            NS + 100,
        )

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].instrument, "AAPL")

        with EventJournal(":memory:") as journal:
            journal.append(events)

            self.assertEqual(
                journal.as_of(NS + 100)[0]["payload"]["p"],
                "185.1234",
            )

    @patch("marketmind.data.providers.fetch_json")
    def test_alpaca_read_only_request(self, fetch):
        fetch.return_value = {
            "trades": {
                "AAPL": {"t": T, "p": "185.1234", "s": 10}
            }
        }, NS + 100

        events = fetch_latest_trades(
            ["aapl"], "test-key", "test-secret"
        )

        self.assertEqual(len(events), 1)

        url, headers = fetch.call_args.args

        self.assertTrue(
            url.startswith("https://data.alpaca.markets/")
        )

        self.assertIn("feed=iex", url)

        self.assertEqual(
            headers["APCA-API-KEY-ID"], "test-key"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
