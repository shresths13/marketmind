import unittest

from marketmind.data.journal import timestamp_ns

from marketmind.rl.execution import (
    Action,
    MarketTick,
)

from marketmind.rl.qlearning import (
    QPolicy,
    immediate,
    run_policy,
)

from marketmind.rl.quote_replay import (
    MINUTE,
    quote_windows,
    quote_tape,
    guarded_action,
)


def fixture():
    start = timestamp_ns(
        "2025-04-01T13:30:00Z"
    )

    return [
        {
            "symbol": "TEST",
            "session": "2025-04-01",
            "decision_ns": start + i * MINUTE,
            "quote_ns": start + i * MINUTE - 100,
            "age_ns": 100,
            "status": "valid",
            "bid": 99.98,
            "ask": 100.02,
        }
        for i in range(1, 61)
    ]


class QuoteReplayTests(unittest.TestCase):

    def test_complete_windows(self):
        windows, skipped = quote_windows(fixture())

        self.assertEqual(len(windows), 7)
        self.assertEqual(skipped, 0)

    def test_missing_quote_excludes_window(self):
        rows = fixture()
        del rows[3]

        windows, skipped = quote_windows(rows)

        self.assertEqual(len(windows), 6)
        self.assertEqual(skipped, 1)

    def test_future_quote_rejected(self):
        rows = fixture()

        rows[0]["quote_ns"] = (
            rows[0]["decision_ns"] + 1
        )

        with self.assertRaises(ValueError):
            quote_windows(rows)

    def test_price_normalization(self):
        tape = quote_tape(
            fixture()[:8], "abundant"
        )

        self.assertEqual(tape[0].reference, 10000)
        self.assertEqual(tape[0].half_spread, 2)

    def test_wide_spread_native_execution(self):
        tape = (
            MarketTick(10000, 250, 0),
        ) * 8

        result = run_policy(tape, immediate)

        self.assertEqual(result["filled"], 12)
        self.assertAlmostEqual(result["shortfall"], 250)

    def test_guarded_unknown_state(self):
        agent = QPolicy()

        state = (8, 12, 250, 0)

        self.assertEqual(
            guarded_action(agent, state),
            Action.PASSIVE,
        )

    def test_guard_preserves_supported_action(self):
        agent = QPolicy()

        state = (8, 12, 2, 0)

        agent.values[
            (state, Action.AGGRESSIVE)
        ] = 5.0

        self.assertEqual(
            guarded_action(agent, state),
            Action.AGGRESSIVE,
        )

    def test_terminal_guard(self):
        self.assertEqual(
            guarded_action(
                QPolicy(), (1, 12, 250, 0)
            ),
            Action.AGGRESSIVE,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
