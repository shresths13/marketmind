import io
import json
import os
import tempfile
import unittest

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import Mock, patch
from uuid import uuid4

from marketmind.paper_execution import (
    PaperExecution, OrderRiskError
)
from marketmind.paper_broker import BrokerError


class TestPaperConcurrency(unittest.TestCase):

    def setUp(self):
        env = patch.dict(os.environ, {
            "MARKETMIND_PAPER_KEY": "test-key",
            "MARKETMIND_PAPER_SECRET": "test-secret",
        })
        env.start()
        self.addCleanup(env.stop)

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        self.path = Path(temp.name) / "test.sqlite3"
        self.first = PaperExecution(self.path)
        self.second = PaperExecution(self.path)
        self.client_id = self.first.new_client_order_id()
        self.broker_id = str(uuid4())

        self.account = {
            "status": "ACTIVE",
            "trading_blocked": False,
            "account_blocked": False,
            "cash": "100000",
        }

        for broker in (self.first, self.second):
            broker.account = Mock(return_value=self.account)
            broker._opener.open = Mock(
                side_effect=AssertionError(
                    "Unexpected network request"
                )
            )

    def race(self, operation):
        barrier = Barrier(2)

        def worker(broker):
            barrier.wait(timeout=5)

            try:
                operation(broker)
                return "accepted"
            except OrderRiskError:
                return "blocked"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(
                worker, (self.first, self.second)
            ))

        self.assertCountEqual(
            results, ["accepted", "blocked"]
        )

    def test_concurrent_duplicate_submission(self):
        for broker in (self.first, self.second):
            broker._opener.open = Mock(
                return_value=io.BytesIO(json.dumps({
                    "id": self.broker_id,
                    "client_order_id": self.client_id,
                    "status": "accepted",
                }).encode())
            )

        self.race(lambda broker: broker.submit_buy(
            "AAPL", 1, "1.00",
            self.client_id, confirmed=True,
        ))

        requests = sum(
            broker._opener.open.call_count
            for broker in (self.first, self.second)
        )

        self.assertEqual(requests, 1)

        history = self.first.ledger.history(self.client_id)
        self.assertEqual(
            [event["event_type"] for event in history],
            ["ATTEMPTED", "BROKER_RESPONSE"],
        )

    def test_concurrent_duplicate_cancellation(self):
        payload = self.first.prepare_order(
            "AAPL", 1, "1.00", self.client_id
        )
        self.first.ledger.claim(payload)

        for broker in (self.first, self.second):
            broker.reconcile = Mock(return_value={
                "id": self.broker_id,
                "client_order_id": self.client_id,
                "status": "new",
            })

            response = io.BytesIO()
            response.getcode = lambda: 204

            broker._opener.open = Mock(
                return_value=response
            )

        self.race(lambda broker: broker.cancel_order(
            self.client_id, confirmed=True
        ))

        requests = sum(
            broker._opener.open.call_count
            for broker in (self.first, self.second)
        )

        self.assertEqual(requests, 1)

        history = self.first.ledger.history(self.client_id)
        self.assertEqual(
            [event["event_type"] for event in history],
            [
                "ATTEMPTED",
                "CANCEL_ATTEMPTED",
                "CANCEL_REQUEST_ACCEPTED",
            ],
        )

    def test_ledger_failure_blocks_submission(self):
        with patch.object(
            self.first.ledger, "claim",
            side_effect=BrokerError("Ledger unavailable"),
        ):
            with self.assertRaises(BrokerError):
                self.first.submit_buy(
                    "AAPL", 1, "1.00",
                    self.client_id, confirmed=True,
                )

        self.first._opener.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
