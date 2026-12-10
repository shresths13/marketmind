"""Persistent point-in-time financial event storage."""

import hashlib
import json
import re
import sqlite3

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

MAX_NS = 2**63 - 1

TIMESTAMP = re.compile(
    r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})"
    r"(?:\.(\d{1,9}))?"
    r"(Z|[+-]\d{2}:\d{2})"
)


def timestamp_ns(value: str) -> int:
    """Parse timezone-aware timestamps without float rounding."""

    match = TIMESTAMP.fullmatch(value)

    if match is None:
        raise ValueError("Invalid timezone-aware timestamp")

    base, fraction, zone = match.groups()

    dt = datetime.fromisoformat(
        base + ("+00:00" if zone == "Z" else zone)
    )

    epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)

    delta = dt - epoch

    seconds = delta.days * 86400 + delta.seconds

    nanos = int((fraction or "").ljust(9, "0"))

    result = seconds * 1_000_000_000 + nanos

    if not 0 <= result <= MAX_NS:
        raise ValueError("Timestamp outside storage range")

    return result


def canonical_json(value) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


@dataclass(frozen=True)
class FinancialEvent:
    source: str
    instrument: str
    kind: str
    source_time: str
    observed_ns: int
    payload: dict

    def encode(self):
        if not all(
            isinstance(v, str) and v.strip()
            for v in (self.source, self.instrument, self.kind)
        ):
            raise ValueError("Missing event identity")

        if (
            type(self.observed_ns) is not int
            or not 0 <= self.observed_ns <= MAX_NS
        ):
            raise ValueError("Invalid observation timestamp")

        if not isinstance(self.payload, dict):
            raise ValueError("Expected object payload")

        source_ns = timestamp_ns(self.source_time)

        available_ns = max(source_ns, self.observed_ns)

        payload = canonical_json(self.payload)

        identity = canonical_json([
            self.source,
            self.instrument,
            self.kind,
            source_ns,
            self.payload,
        ])

        event_id = hashlib.sha256(
            identity.encode("utf-8")
        ).hexdigest()

        return (
            event_id,
            self.source,
            self.instrument,
            self.kind,
            self.source_time,
            source_ns,
            self.observed_ns,
            available_ns,
            payload,
        )


class EventJournal:
    def __init__(self, path):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)

        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row

        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA busy_timeout=5000")

        self.connection.executescript("""
            CREATE TABLE IF NOT EXISTS financial_events (
                sequence INTEGER PRIMARY KEY,
                event_id TEXT NOT NULL UNIQUE,
                source TEXT NOT NULL,
                instrument TEXT NOT NULL,
                kind TEXT NOT NULL,
                source_time TEXT NOT NULL,
                source_ns INTEGER NOT NULL,
                observed_ns INTEGER NOT NULL,
                available_ns INTEGER NOT NULL,
                payload TEXT NOT NULL,

                CHECK(available_ns >= source_ns),
                CHECK(available_ns >= observed_ns)
            );

            CREATE INDEX IF NOT EXISTS idx_event_availability
                ON financial_events(available_ns, sequence);

            CREATE INDEX IF NOT EXISTS idx_instrument_availability
                ON financial_events(
                    instrument, available_ns, sequence
                );
        """)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.connection.close()

    def append(self, events):
        """Insert a batch atomically; retain first recorded observation."""

        inserted = 0

        with self.connection:
            for event in events:
                cursor = self.connection.execute("""
                    INSERT INTO financial_events (
                        event_id,
                        source,
                        instrument,
                        kind,
                        source_time,
                        source_ns,
                        observed_ns,
                        available_ns,
                        payload
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(event_id) DO NOTHING
                """, event.encode())

                inserted += cursor.rowcount

        return inserted

    def as_of(self, cutoff_ns, instrument=None):
        """Return only information eligible at the specified cutoff."""

        if (
            type(cutoff_ns) is not int
            or not 0 <= cutoff_ns <= MAX_NS
        ):
            raise ValueError("Invalid query cutoff")

        query = """
            SELECT * FROM financial_events
            WHERE available_ns <= ?
        """

        parameters = [cutoff_ns]

        if instrument is not None:
            query += " AND instrument = ?"
            parameters.append(instrument)

        query += " ORDER BY available_ns, sequence"

        result = []

        for row in self.connection.execute(query, parameters):
            event = dict(row)
            event["payload"] = json.loads(event["payload"])
            result.append(event)

        return result

    def count(self):
        return self.connection.execute(
            "SELECT COUNT(*) FROM financial_events"
        ).fetchone()[0]
