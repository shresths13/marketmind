import unittest

from marketmind.data.journal import timestamp_ns

from marketmind.data.quotes import (
    SECOND,
    download_quotes,
    quote_values,
    sample_quotes,
)


BASE = {
    "t": "2025-04-01T13:30:00Z",
    "bp": 99,
    "ap": 101,
    "bs": 10,
    "as": 20,
}

START = BASE["t"]
END = "2025-04-01T13:31:00Z"


class QuoteTests(unittest.TestCase):

    def test_spread_calculation(self):
        result = quote_values(BASE)

        self.assertEqual(result["midpoint"], 100)
        self.assertEqual(result["spread_bp"], 200)

    def test_invalid_quotes(self):
        for row in (
            {**BASE, "bp": 102},
            {**BASE, "bp": 101},
            {**BASE, "bp": 0},
            {**BASE, "as": 0},
            {**BASE, "ap": "NaN"},
        ):
            self.assertIsNone(quote_values(row))

    def test_future_quote_excluded(self):
        cutoff = timestamp_ns(START) + SECOND

        future = {
            **BASE,
            "t": "2025-04-01T13:30:01Z",
            "ap": 200,
        }

        result = sample_quotes(
            [BASE, future], [cutoff]
        )[0]

        self.assertEqual(result["ask"], 101)
        self.assertEqual(result["age_ns"], SECOND)

    def test_stale_quote(self):
        cutoff = timestamp_ns(START) + 31 * SECOND

        result = sample_quotes(
            [BASE], [cutoff]
        )[0]

        self.assertEqual(result["status"], "stale")

    def test_missing_quote(self):
        result = sample_quotes(
            [BASE], [timestamp_ns(START)]
        )[0]

        self.assertEqual(result["status"], "missing")

    def test_invalid_latest_not_bridged(self):
        invalid = {
            **BASE,
            "t": "2025-04-01T13:30:01Z",
            "bs": 0,
        }

        cutoff = timestamp_ns(START) + 2 * SECOND

        result = sample_quotes(
            [BASE, invalid], [cutoff]
        )[0]

        self.assertEqual(result["status"], "invalid")

    def test_pagination(self):
        responses = iter([
            {
                "quotes": {"AAPL": [BASE]},
                "next_page_token": "next",
            },
            {
                "quotes": {"MSFT": [BASE]},
                "next_page_token": None,
            },
        ])

        urls = []

        def fetcher(url, headers):
            urls.append(url)
            return next(responses), timestamp_ns(END)

        result = download_quotes(
            ["AAPL", "MSFT"],
            START, END,
            "dummy", "dummy",
            fetcher=fetcher,
            sleeper=lambda _: None,
        )

        self.assertEqual(result["pages"], 2)
        self.assertEqual(len(result["quotes"]["AAPL"]), 1)
        self.assertEqual(len(result["quotes"]["MSFT"]), 1)
        self.assertIn("page_token=next", urls[1])

    def test_pagination_loop_rejected(self):
        def fetcher(url, headers):
            return {
                "quotes": {"AAPL": [BASE]},
                "next_page_token": "repeat",
            }, timestamp_ns(END)

        with self.assertRaises(ValueError):
            download_quotes(
                ["AAPL"], START, END,
                "dummy", "dummy",
                fetcher=fetcher,
                sleeper=lambda _: None,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
