"""Read-only market data streaming with bounded reconnection."""

import json
import math
import re
import time

from collections import Counter
from dataclasses import dataclass, field

from websockets.exceptions import ConnectionClosed
from websockets.sync.client import connect

from .journal import FinancialEvent, timestamp_ns


ENDPOINTS = {
    "test": "wss://stream.data.alpaca.markets/v2/test",
    "iex": "wss://stream.data.alpaca.markets/v2/iex",
}

SOURCES = {
    "test": "alpaca_test_stream",
    "iex": "alpaca_iex_stream",
}


class ProtocolError(RuntimeError):
    pass


class TransientProviderError(RuntimeError):
    pass


@dataclass
class StreamStats:
    subscriptions: int = 0
    reconnects: int = 0
    frames: int = 0
    observations: int = 0
    inserted: int = 0
    duplicates: int = 0
    receive_timeouts: int = 0
    ignored_messages: int = 0
    maximum_source_age_ms: float | None = None
    by_symbol: Counter = field(default_factory=Counter)


def normalize_symbols(feed, symbols):
    if feed not in ENDPOINTS:
        raise ValueError("Unsupported feed")

    symbols = tuple(dict.fromkeys(
        symbol.strip().upper() for symbol in symbols
    ))

    if feed == "test":
        if symbols != ("FAKEPACA",):
            raise ValueError("Test feed requires FAKEPACA")

    elif (
        not 1 <= len(symbols) <= 10
        or not all(
            re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", s)
            for s in symbols
        )
        or "FAKEPACA" in symbols
    ):
        raise ValueError("Invalid equity subscription")

    return symbols


def decode_frame(raw):
    messages = json.loads(raw, parse_float=str)

    if not isinstance(messages, list) or not messages:
        raise ProtocolError("Expected nonempty message array")

    if not all(isinstance(m, dict) for m in messages):
        raise ProtocolError("Malformed provider message")

    return messages


def check_provider_error(message):
    if message.get("T") != "error":
        return

    code = message.get("code")

    if type(code) is not int:
        raise ProtocolError("Malformed provider error")

    if code in {407, 500}:
        raise TransientProviderError(
            f"Provider error {code}"
        )

    # Do not log arbitrary provider text or credentials.
    raise ProtocolError(f"Provider error {code}")


def expect_success(socket, expected):
    messages = decode_frame(socket.recv(timeout=5))

    for message in messages:
        check_provider_error(message)

    if len(messages) != 1 or (
        messages[0].get("T"),
        messages[0].get("msg"),
    ) != ("success", expected):
        raise ProtocolError(
            f"Expected {expected} acknowledgement"
        )


def establish_session(socket, symbols, key, secret):
    expect_success(socket, "connected")

    socket.send(json.dumps({
        "action": "auth",
        "key": key,
        "secret": secret,
    }))

    expect_success(socket, "authenticated")

    socket.send(json.dumps({
        "action": "subscribe",
        "trades": list(symbols),
        "quotes": list(symbols),
    }))

    messages = decode_frame(socket.recv(timeout=5))

    for message in messages:
        check_provider_error(message)

    if len(messages) != 1:
        raise ProtocolError("Invalid subscription response")

    response = messages[0]

    if response.get("T") != "subscription":
        raise ProtocolError("Subscription not acknowledged")

    for channel in ("trades", "quotes"):
        if not isinstance(response.get(channel), list):
            raise ProtocolError("Missing channel confirmation")

        if set(response[channel]) != set(symbols):
            raise ProtocolError(
                "Unexpected subscription symbols"
            )


def parse_market_frame(messages, feed, symbols, observed_ns):
    events = []
    ignored = 0

    for message in messages:
        check_provider_error(message)

        kind = {
            "t": "trade",
            "q": "quote",
        }.get(message.get("T"))

        if kind is None:
            ignored += 1
            continue

        symbol = message.get("S")

        if symbol not in symbols:
            raise ProtocolError("Unexpected market symbol")

        timestamp = message.get("t")

        if not isinstance(timestamp, str):
            raise ProtocolError("Missing source timestamp")

        timestamp_ns(timestamp)

        required = (
            ("p", "s")
            if kind == "trade"
            else ("bp", "bs", "ap", "as")
        )

        if any(name not in message for name in required):
            raise ProtocolError("Incomplete market observation")

        events.append(FinancialEvent(
            source=SOURCES[feed],
            instrument=symbol,
            kind=kind,
            source_time=timestamp,
            observed_ns=observed_ns,
            payload=message,
        ))

    return events, ignored


def ingest_frame(journal, events, stats):
    inserted = journal.append(events)

    stats.observations += len(events)
    stats.inserted += inserted
    stats.duplicates += len(events) - inserted

    for event in events:
        stats.by_symbol[event.instrument] += 1

        age_ms = (
            event.observed_ns
            - timestamp_ns(event.source_time)
        ) / 1_000_000

        if stats.maximum_source_age_ms is None:
            stats.maximum_source_age_ms = age_ms
        else:
            stats.maximum_source_age_ms = max(
                stats.maximum_source_age_ms, age_ms
            )


def collect_stream(
    journal,
    feed,
    symbols,
    key,
    secret,
    duration=30,
    max_reconnects=3,
    max_frames=None,
    connector=connect,
    emit=print,
    sleeper=time.sleep,
):
    symbols = normalize_symbols(feed, symbols)

    if not key or not secret:
        raise ValueError("Missing provider credentials")

    if not math.isfinite(duration) or not 1 <= duration <= 3600:
        raise ValueError("Duration must be 1 to 3600 seconds")

    if not 0 <= max_reconnects <= 10:
        raise ValueError("Invalid reconnect budget")

    if max_frames is not None and max_frames < 1:
        raise ValueError("Invalid frame budget")

    deadline = time.monotonic() + duration
    stats = StreamStats()

    while time.monotonic() < deadline:
        try:
            with connector(
                ENDPOINTS[feed],
                open_timeout=10,
                close_timeout=3,
                ping_interval=10,
                ping_timeout=10,
                max_size=1_048_576,
                max_queue=64,
            ) as socket:

                establish_session(
                    socket, symbols, key, secret
                )

                stats.subscriptions += 1

                emit(
                    f"Subscribed: {feed} | "
                    f"{', '.join(symbols)}"
                )

                last_data = time.monotonic()

                while time.monotonic() < deadline:
                    remaining = deadline - time.monotonic()

                    try:
                        raw = socket.recv(
                            timeout=min(5, max(0, remaining))
                        )
                    except TimeoutError:
                        stats.receive_timeouts += 1

                        silence = time.monotonic() - last_data

                        emit(
                            f"No message; last market data "
                            f"{silence:.1f}s ago. "
                            "Silence alone is not a disconnect."
                        )

                        continue

                    observed_ns = time.time_ns()

                    messages = decode_frame(raw)

                    events, ignored = parse_market_frame(
                        messages,
                        feed,
                        symbols,
                        observed_ns,
                    )

                    stats.frames += 1
                    stats.ignored_messages += ignored

                    if events:
                        ingest_frame(
                            journal, events, stats
                        )

                        last_data = time.monotonic()

                    if (
                        max_frames is not None
                        and stats.frames >= max_frames
                    ):
                        return stats

                return stats

        except (
            OSError,
            TimeoutError,
            ConnectionClosed,
            TransientProviderError,
        ) as error:

            if stats.reconnects >= max_reconnects:
                raise RuntimeError(
                    "Reconnect budget exhausted; "
                    "previously committed data retained"
                ) from None

            remaining = deadline - time.monotonic()

            if remaining <= 0:
                raise RuntimeError(
                    "Stream ended during connection recovery"
                ) from None

            delay = min(
                2 ** stats.reconnects,
                8,
                remaining,
            )

            stats.reconnects += 1

            emit(
                f"Connection interrupted "
                f"({type(error).__name__}); "
                f"retry {stats.reconnects} in {delay:.1f}s"
            )

            sleeper(delay)

    raise RuntimeError("Stream duration expired before recovery")
