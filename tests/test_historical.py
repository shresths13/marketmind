import json
import tempfile
import unittest

from pathlib import Path
from urllib.parse import parse_qs, urlparse

from marketmind.data.historical import (
    download_bars,
    save_dataset,
    validate_bar,
    verify_dataset,
)


START = "2025-01-01T00:00:00Z"
END = "2025-01-10T00:00:00Z"

BAR = {
    "t": "2025-01-02T05:00:00Z",
    "o": "100.25",
    "h": "102.50",
    "l": "99.75",
    "c": "101.50",
    "v": 1000,
    "n": 100,
    "vw": "101.25",
}


def collect(pages, symbols=("AAPL",), max_pages=100):
    responses = iter(pages)
    requests = []

    def fetcher(url, headers):
        requests.append(parse_qs(urlparse(url).query))

        return next(responses), 1800000000000000000

    dataset = download_bars(
        symbols, START, END,
        "dummy-key", "dummy-secret",
        fetcher=fetcher,
        sleeper=lambda _: None,
        max_pages=max_pages,
    )

    return dataset, requests


class HistoricalTests(unittest.TestCase):
    def test_pagination(self):
        dataset, requests = collect([
            {
                "bars": {"AAPL": [BAR]},
                "next_page_token": "page-two",
            },
            {
                "bars": {"MSFT": [BAR]},
                "next_page_token": None,
            },
        ], ("AAPL", "MSFT"))

        self.assertEqual(len(dataset["records"]), 2)
        self.assertEqual(dataset["collection"]["pages"], 2)
        self.assertEqual(
            requests[1]["page_token"], ["page-two"]
        )

        self.assertEqual(requests[0]["feed"], ["iex"])
        self.assertEqual(requests[0]["adjustment"], ["raw"])
        self.assertEqual(requests[0]["asof"], ["-"])

    def test_ohlc_validation(self):
        validate_bar(BAR)

        for invalid in (
            {**BAR, "h": "90"},
            {**BAR, "c": "NaN"},
            {**BAR, "v": -1},
            {**BAR, "o": "0"},
        ):
            with self.assertRaises(ValueError):
                validate_bar(invalid)

    def test_exact_duplicates(self):
        dataset, _ = collect([{
            "bars": {"AAPL": [BAR, BAR]},
            "next_page_token": None,
        }])

        self.assertEqual(len(dataset["records"]), 1)

        self.assertEqual(
            dataset["collection"]["duplicates"], 1
        )

    def test_conflicting_duplicate(self):
        with self.assertRaises(ValueError):
            collect([{
                "bars": {
                    "AAPL": [
                        BAR,
                        {**BAR, "c": "102.00"},
                    ]
                },
                "next_page_token": None,
            }])

    def test_pagination_loop(self):
        page = {
            "bars": {"AAPL": [BAR]},
            "next_page_token": "repeated",
        }

        with self.assertRaises(ValueError):
            collect([page, page])

    def test_page_budget(self):
        with self.assertRaises(RuntimeError):
            collect([{
                "bars": {"AAPL": [BAR]},
                "next_page_token": "next",
            }], max_pages=1)

    def test_missing_symbol(self):
        with self.assertRaises(ValueError):
            collect([{
                "bars": {"AAPL": [BAR]},
                "next_page_token": None,
            }], ("AAPL", "MSFT"))

    def test_interval_validation(self):
        with self.assertRaises(ValueError):
            collect([{
                "bars": {
                    "AAPL": [
                        {**BAR, "t": "2024-12-01T00:00:00Z"}
                    ]
                },
                "next_page_token": None,
            }])

    def test_dataset_memory_isolation(self):
        original = dict(BAR)

        dataset, _ = collect([{
            "bars": {"AAPL": [BAR]},
            "next_page_token": None,
        }])

        returned_bar = dataset["records"][0]["bar"]

        self.assertIsNot(returned_bar, BAR)

        returned_bar["c"] = "999"

        self.assertEqual(BAR, original)

        with self.assertRaises(ValueError):
            verify_dataset(dataset)

    def test_dataset_integrity(self):
        dataset, _ = collect([{
            "bars": {"AAPL": [BAR]},
            "next_page_token": None,
        }])

        self.assertTrue(verify_dataset(dataset))

        with tempfile.TemporaryDirectory() as directory:
            path = save_dataset(dataset, directory)

            restored = json.loads(
                Path(path).read_text()
            )

            self.assertTrue(verify_dataset(restored))

        dataset["records"][0]["bar"]["c"] = "999"

        with self.assertRaises(ValueError):
            verify_dataset(dataset)


if __name__ == "__main__":
    unittest.main(verbosity=2)
