import copy
import math
import unittest

from datetime import date, timedelta
from urllib.parse import parse_qs, urlparse

from marketmind.data.historical import download_bars
from marketmind.data.journal import timestamp_ns

from marketmind.research.features import (
    build_rows,
    expected_sessions,
    log_return,
    market_date,
    rms,
)


def fixture():
    sessions = [
        (date(2025, 1, 1) + timedelta(days=i))
        .isoformat()
        for i in range(32)
    ]

    records = []

    for i, day in enumerate(sessions):
        price = 100 + i
        timestamp = day + "T05:00:00Z"

        records.append({
            "symbol": "TEST",
            "timestamp_ns": timestamp_ns(timestamp),
            "bar": {
                "t": timestamp,
                "o": str(price),
                "h": str(price + 2),
                "l": str(price - 2),
                "c": str(price),
                "v": 1000,
                "n": 100,
            },
        })

    return records, sessions


class FeatureTests(unittest.TestCase):
    def test_volatility_formula(self):
        self.assertAlmostEqual(
            rms([0.03, 0.04]),
            math.sqrt((0.03**2 + 0.04**2) / 2),
        )

    def test_feature_values(self):
        records, sessions = fixture()

        rows, _ = build_rows(records, sessions)

        self.assertEqual(len(rows), 7)

        row = rows[0]

        self.assertEqual(
            row["feature_date"], sessions[20]
        )

        self.assertEqual(
            row["label_end"], sessions[25]
        )

        self.assertAlmostEqual(
            row["features"]["momentum_20d"],
            math.log(120 / 100),
        )

        expected = rms([
            log_return(100 + i, 99 + i)
            for i in range(21, 26)
        ])

        self.assertAlmostEqual(
            row["target_volatility_5d"],
            expected,
        )

    def test_future_mutation_does_not_change_features(self):
        records, sessions = fixture()

        original, _ = build_rows(records, sessions)

        changed = copy.deepcopy(records)

        changed[22]["bar"].update({
            "c": "200",
            "h": "202",
        })

        alternative, _ = build_rows(
            changed, sessions
        )

        self.assertEqual(
            original[0]["features"],
            alternative[0]["features"],
        )

        self.assertNotEqual(
            original[0]["target_volatility_5d"],
            alternative[0]["target_volatility_5d"],
        )

    def test_missing_session_not_silently_bridged(self):
        records, sessions = fixture()

        del records[10]

        rows, coverage = build_rows(
            records, sessions
        )

        self.assertEqual(rows, [])

        self.assertEqual(
            coverage["TEST"]["missing_sessions"],
            [sessions[10]],
        )

        self.assertEqual(
            coverage["TEST"]["skipped_windows"], 7
        )

    def test_duplicate_session_rejected(self):
        records, sessions = fixture()

        with self.assertRaises(ValueError):
            build_rows(
                records + [records[0]],
                sessions,
            )

    def test_symbol_isolation(self):
        records, sessions = fixture()

        other = copy.deepcopy(records)

        for record in other:
            record["symbol"] = "OTHER"

            for field in ("o", "h", "l", "c"):
                record["bar"][field] = str(
                    float(record["bar"][field]) * 10
                )

        rows, _ = build_rows(
            records + other, sessions
        )

        self.assertEqual(len(rows), 14)

        for name in rows[0]["features"]:
            self.assertAlmostEqual(
                rows[0]["features"][name],
                rows[1]["features"][name],
            )

    def test_exchange_calendar_holidays(self):
        sessions = expected_sessions(
            "2025-01-01",
            "2025-01-10",
        )

        self.assertNotIn("2025-01-01", sessions)
        self.assertNotIn("2025-01-04", sessions)
        self.assertNotIn("2025-01-09", sessions)
        self.assertIn("2025-01-10", sessions)

    def test_market_timezone(self):
        ns = timestamp_ns(
            "2025-01-02T02:00:00Z"
        )

        self.assertEqual(
            market_date(ns), "2025-01-01"
        )

    def test_split_adjustment_request(self):
        records, _ = fixture()
        requests = []

        def fetcher(url, headers):
            requests.append(
                parse_qs(urlparse(url).query)
            )

            return {
                "bars": {
                    "TEST": [records[0]["bar"]]
                },
                "next_page_token": None,
            }, timestamp_ns("2025-02-01T00:00:00Z")

        dataset = download_bars(
            ["TEST"],
            "2025-01-01T00:00:00Z",
            "2025-01-10T00:00:00Z",
            "dummy-key",
            "dummy-secret",
            adjustment="split",
            fetcher=fetcher,
        )

        self.assertEqual(
            requests[0]["adjustment"], ["split"]
        )

        self.assertEqual(
            dataset["request"]["adjustment"],
            "split",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
