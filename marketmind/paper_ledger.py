"""Persistent paper order attempts and execution audit history."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from marketmind.paper_broker import BrokerError


class ExecutionLedger:

    def __init__(self, path=None):
        self.path = Path(path or (
            Path.home() / ".marketmind" /
            "paper" / "execution.sqlite3"
        ))

        self.path.parent.mkdir(
            parents=True, exist_ok=True, mode=0o700
        )

        with closing(self.connect()) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS orders (
                    client_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS events (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    client_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    created_at TEXT NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(client_id)
                        REFERENCES orders(client_id)
                );
            """)

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def claim(self, payload):
        client_id = payload["client_order_id"]

        try:
            with closing(self.connect()) as db, db:
                result = db.execute(
                    "INSERT INTO orders (client_id, payload) "
                    "VALUES (?, ?) "
                    "ON CONFLICT(client_id) DO NOTHING",
                    (client_id, json.dumps(payload, sort_keys=True)),
                )

                if result.rowcount != 1:
                    return False

                db.execute(
                    "INSERT INTO events "
                    "(client_id, event_type, detail) "
                    "VALUES (?, ?, ?)",
                    (client_id, "ATTEMPTED", "{}"),
                )

            return True

        except sqlite3.Error:
            raise BrokerError(
                f"Ledger unavailable; submission blocked: {client_id}"
            ) from None

    def record(self, client_id, event_type, detail=None):
        try:
            with closing(self.connect()) as db, db:
                db.execute(
                    "INSERT INTO events "
                    "(client_id, event_type, detail) "
                    "SELECT client_id, ?, ? FROM orders "
                    "WHERE client_id = ?",
                    (
                        event_type,
                        json.dumps(detail or {}, sort_keys=True),
                        client_id,
                    ),
                )
        except sqlite3.Error:
            raise BrokerError(
                f"Ledger update failed; reconcile {client_id}"
            ) from None

    def history(self, client_id):
        with closing(self.connect()) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute(
                "SELECT sequence, event_type, detail, created_at "
                "FROM events WHERE client_id = ? "
                "ORDER BY sequence",
                (client_id,),
            ).fetchall()

        return [
            {
                **dict(row),
                "detail": json.loads(row["detail"]),
            }
            for row in rows
        ]


    def claim_cancellation(self, client_id, broker_id):
        try:
            with closing(self.connect()) as db, db:
                result = db.execute(
                    """
                    INSERT INTO events
                        (client_id, event_type, detail)
                    SELECT client_id, 'CANCEL_ATTEMPTED', ?
                    FROM orders
                    WHERE client_id = ?
                    AND NOT EXISTS (
                        SELECT 1 FROM events
                        WHERE client_id = ?
                        AND event_type = 'CANCEL_ATTEMPTED'
                    )
                    """,
                    (
                        json.dumps({"broker_id": broker_id}),
                        client_id,
                        client_id,
                    ),
                )
                return result.rowcount == 1
        except sqlite3.Error:
            raise BrokerError(
                "Cancellation ledger unavailable"
            ) from None
