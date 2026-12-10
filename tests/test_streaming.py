import json
import unittest

from contextlib import contextmanager

from marketmind.data.journal import (
    EventJournal,
    timestamp_ns,
)

from marketmind.data.streaming import (
    ProtocolError,
    StreamStats,
    collect_stream,
    decode_frame,
    ingest_frame,
    normalize_symbols,
    parse_market_frame,
)


T = "2025-01-02T15:30:00.123456789Z"
NS = timestamp_ns(T)

TRADE = {
    "T": "t",
    "S": "FAKEPACA",
    "t": T,
    "p": "185.1234",
    "s": 10,
    "i": 123,
}

QUOTE = {
    "T": "q",
    "S": "FAKEPACA",
    "t": T,
    "bp": "185.10",
    "bs": 5,
    "ap": "185.20",
    "as": 4,
}


class FakeSocket:
    def __init__(self, frames):
        self.frames = iter(frames)
        self.sent = []

    def recv(self, timeout=None):
        frame = next(self.frames)

        if isinstance(frame, Exception):
            raise frame

        return json.dumps(frame)

    def send(self, message):
        self.sent.append(json.loads(message))


def handshake():
    return [
        [{"T": "success", "msg": "connected"}],
        [{"T": "success", "msg": "authenticated"}],
        [{
            "T": "subscription",
            "trades": ["FAKEPACA"],
            "quotes": ["FAKEPACA"],
        }],
    ]


class StreamingTests(unittest.TestCase):
    def test_decimal_precision(self):
        decoded = decode_frame(
            '[{"T":"t","p":185.123456789}]'
        )

        self.assertEqual(
            decoded[0]["p"], "185.123456789"
        )

    def test_batched_trade_and_quote(self):
        events, ignored = parse_market_frame(
            [TRADE, QUOTE],
            "test", ("FAKEPACA",), NS + 100,
        )

        self.assertEqual(ignored, 0)

        self.assertEqual(
            [event.kind for event in events],
            ["trade", "quote"],
        )

        self.assertEqual(
            events[0].source, "alpaca_test_stream"
        )

    def test_duplicate_and_temporal_integrity(self):
        events, _ = parse_market_frame(
            [TRADE],
            "test", ("FAKEPACA",), NS + 100,
        )

        with EventJournal(":memory:") as journal:
            stats = StreamStats()

            ingest_frame(journal, events, stats)
            ingest_frame(journal, events, stats)

            self.assertEqual(stats.inserted, 1)
            self.assertEqual(stats.duplicates, 1)
            self.assertEqual(journal.count(), 1)

            self.assertEqual(
                journal.as_of(NS + 99), []
            )

            self.assertEqual(
                len(journal.as_of(NS + 100)), 1
            )

    def test_feed_separation(self):
        with self.assertRaises(ValueError):
            normalize_symbols("test", ["AAPL"])

        with self.assertRaises(ValueError):
            normalize_symbols("iex", ["FAKEPACA"])

    def test_unexpected_symbol(self):
        with self.assertRaises(ProtocolError):
            parse_market_frame(
                [{**TRADE, "S": "AAPL"}],
                "test", ("FAKEPACA",), NS,
            )

    def test_provider_error(self):
        with self.assertRaises(ProtocolError):
            parse_market_frame(
                [{"T": "error", "code": 402}],
                "test", ("FAKEPACA",), NS,
            )

    def test_missing_fields(self):
        malformed = dict(TRADE)
        del malformed["p"]

        with self.assertRaises(ProtocolError):
            parse_market_frame(
                [malformed],
                "test", ("FAKEPACA",), NS,
            )

    def test_authenticated_session(self):
        socket = FakeSocket(
            handshake() + [
                TimeoutError(),
                [TRADE, QUOTE],
                [TRADE],
            ]
        )

        @contextmanager
        def connector(*args, **kwargs):
            yield socket

        with EventJournal(":memory:") as journal:
            stats = collect_stream(
                journal,
                "test", ["FAKEPACA"],
                "dummy-key", "dummy-secret",
                max_frames=2,
                connector=connector,
                emit=lambda _: None,
            )

            self.assertEqual(stats.subscriptions, 1)
            self.assertEqual(stats.receive_timeouts, 1)
            self.assertEqual(stats.observations, 3)
            self.assertEqual(stats.inserted, 2)
            self.assertEqual(stats.duplicates, 1)

            self.assertEqual(
                socket.sent[0]["action"], "auth"
            )

            self.assertEqual(
                socket.sent[1]["action"], "subscribe"
            )

    def test_reconnection_and_resubscription(self):
        first = FakeSocket(
            handshake() + [[TRADE], OSError()]
        )

        second = FakeSocket(
            handshake() + [[TRADE, QUOTE]]
        )

        sessions = iter([first, second])

        @contextmanager
        def connector(*args, **kwargs):
            yield next(sessions)

        with EventJournal(":memory:") as journal:
            stats = collect_stream(
                journal,
                "test", ["FAKEPACA"],
                "dummy-key", "dummy-secret",
                max_frames=2,
                connector=connector,
                emit=lambda _: None,
                sleeper=lambda _: None,
            )

            self.assertEqual(stats.reconnects, 1)
            self.assertEqual(stats.subscriptions, 2)
            self.assertEqual(stats.inserted, 2)
            self.assertEqual(stats.duplicates, 1)
            self.assertEqual(len(second.sent), 2)

    def test_authentication_failure_not_retried(self):
        socket = FakeSocket([
            [{"T": "success", "msg": "connected"}],
            [{"T": "error", "code": 402}],
        ])

        @contextmanager
        def connector(*args, **kwargs):
            yield socket

        with EventJournal(":memory:") as journal:
            with self.assertRaises(ProtocolError):
                collect_stream(
                    journal,
                    "test", ["FAKEPACA"],
                    "dummy-key", "dummy-secret",
                    connector=connector,
                    emit=lambda _: None,
                )

            self.assertEqual(journal.count(), 0)
            self.assertEqual(len(socket.sent), 1)

    def test_retry_budget(self):
        @contextmanager
        def connector(*args, **kwargs):
            raise OSError("Synthetic network failure")
            yield

        with EventJournal(":memory:") as journal:
            with self.assertRaises(RuntimeError):
                collect_stream(
                    journal,
                    "test", ["FAKEPACA"],
                    "dummy-key", "dummy-secret",
                    max_reconnects=1,
                    connector=connector,
                    emit=lambda _: None,
                    sleeper=lambda _: None,
                )

            self.assertEqual(journal.count(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
