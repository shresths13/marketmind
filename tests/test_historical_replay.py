import unittest

from marketmind.data.journal import timestamp_ns

from marketmind.rl.historical_replay import (
    MINUTE,
    extract_windows,
    normalized_prices,
    build_tape,
    session_bounds,
)

from marketmind.rl.qlearning import (
    immediate,
    run_policy,
)


def fixture():
    start = timestamp_ns(
        "2025-04-01T13:30:00Z"
    )

    rows = []

    for i in range(16):
        timestamp = f"2025-04-01T13:{30+i:02}:00Z"
        price = 100 + i / 100

        rows.append({
            "symbol": "TEST",
            "timestamp_ns": timestamp_ns(timestamp),
            "bar": {
                "t": timestamp,
                "o": price,
                "h": price,
                "l": price,
                "c": price,
                "v": 1000,
                "n": 10,
            },
        })

    bounds = {
        "2025-04-01": (
            start, start + 16 * MINUTE
        ),
    }

    return rows, bounds


class HistoricalReplayTests(unittest.TestCase):

    def test_normalization(self):
        prices = normalized_prices(
            [100, 101, 102, 103, 104, 105, 106, 107]
        )

        self.assertEqual(prices[0], 10000)
        self.assertEqual(prices[-1], 10700)

    def test_scale_invariance(self):
        prices = list(range(100, 108))

        self.assertEqual(
            normalized_prices(prices),
            normalized_prices([p * 10 for p in prices]),
        )

    def test_nonoverlapping_windows(self):
        rows, bounds = fixture()

        windows, skipped = extract_windows(
            rows, bounds
        )

        self.assertEqual(len(windows), 2)
        self.assertEqual(skipped, 0)

        self.assertEqual(
            windows[1]["first_bar_ns"]
            - windows[0]["first_bar_ns"],
            8 * MINUTE,
        )

    def test_missing_minute_not_bridged(self):
        rows, bounds = fixture()

        del rows[3]

        windows, skipped = extract_windows(
            rows, bounds
        )

        self.assertEqual(len(windows), 1)
        self.assertEqual(skipped, 1)

    def test_duplicate_rejected(self):
        rows, bounds = fixture()

        with self.assertRaises(ValueError):
            extract_windows(
                rows + [rows[0]], bounds
            )

    def test_paired_price_paths(self):
        rows, bounds = fixture()

        windows, _ = extract_windows(
            rows, bounds
        )

        abundant = build_tape(
            windows[0], "abundant"
        )

        scarce = build_tape(
            windows[0], "scarce"
        )

        self.assertEqual(
            [t.reference for t in abundant],
            [t.reference for t in scarce],
        )

        self.assertNotEqual(abundant, scarce)

    def test_native_execution(self):
        rows, bounds = fixture()

        windows, _ = extract_windows(
            rows, bounds
        )

        tape = build_tape(
            windows[0], "variable"
        )

        result = run_policy(tape, immediate)

        self.assertEqual(result["filled"], 12)

    def test_regular_session(self):
        bounds = session_bounds(
            "2025-04-01", "2025-04-01"
        )

        start, end = bounds["2025-04-01"]

        self.assertEqual(
            end - start, 390 * MINUTE
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
