import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from uuid import uuid4

from marketmind.paper_execution import (
    PaperExecution, OrderRiskError
)
from marketmind.paper_broker import BrokerError


class TestPaperCancellation(unittest.TestCase):

    def setUp(self):
        credentials = patch.dict(os.environ, {
            "MARKETMIND_PAPER_KEY": "test-key",
            "MARKETMIND_PAPER_SECRET": "test-secret",
        }, clear=True)
        credentials.start()
        self.addCleanup(credentials.stop)

        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)

        self.broker = PaperExecution(
            Path(temp.name) / "test.sqlite3"
        )

        self.client_id = self.broker.new_client_order_id()
        self.broker_id = str(uuid4())

        payload = self.broker.prepare_order(
            "AAPL", 1, "150", self.client_id
        )
        self.broker.ledger.claim(payload)

        transport = patch.object(
            self.broker._opener, "open",
            side_effect=AssertionError("Unexpected request"),
        )
        self.transport = transport.start()
        self.addCleanup(transport.stop)

    def order_response(self, status="new", broker_id=None):
        return io.BytesIO(json.dumps({
            "id": broker_id or self.broker_id,
            "client_order_id": self.client_id,
            "status": status,
        }).encode())

    @staticmethod
    def cancel_response(code=204):
        response = io.BytesIO()
        response.getcode = lambda: code
        return response

    def cancel(self):
        return self.broker.cancel_order(
            self.client_id, confirmed=True
        )

    def events(self):
        return [
            event["event_type"]
            for event in self.broker.ledger.history(
                self.client_id
            )
        ]

    def test_successful_cancellation_request(self):
        self.transport.side_effect = [
            self.order_response(),
            self.cancel_response(),
        ]

        result = self.cancel()

        self.assertEqual(
            result["status"], "cancel_request_accepted"
        )
        self.assertTrue(result["reconciliation_required"])

        request = self.transport.call_args.args[0]
        self.assertEqual(request.get_method(), "DELETE")
        self.assertEqual(
            request.full_url,
            "https://paper-api.alpaca.markets/v2/orders/"
            + self.broker_id,
        )
        self.assertEqual(self.events(), [
            "ATTEMPTED", "RECONCILED",
            "CANCEL_ATTEMPTED", "CANCEL_REQUEST_ACCEPTED",
        ])

    def test_confirmation_required(self):
        with self.assertRaises(OrderRiskError):
            self.broker.cancel_order(
                self.client_id, confirmed=False
            )
        self.transport.assert_not_called()

    def test_unknown_order_blocked(self):
        with self.assertRaises(OrderRiskError):
            self.broker.cancel_order(
                self.broker.new_client_order_id(),
                confirmed=True,
            )
        self.transport.assert_not_called()

    def test_noncancellable_states(self):
        for status in (
            "filled", "canceled", "expired",
            "rejected", "pending_cancel",
            "pending_replace",
        ):
            with self.subTest(status=status):
                self.transport.reset_mock()
                self.transport.side_effect = [
                    self.order_response(status)
                ]

                with self.assertRaises(OrderRiskError):
                    self.cancel()

                self.transport.assert_called_once()

    def test_invalid_broker_id(self):
        self.transport.side_effect = [
            self.order_response(broker_id="../invalid")
        ]

        with self.assertRaises(BrokerError):
            self.cancel()

        self.transport.assert_called_once()

    def test_http_rejection(self):
        self.transport.side_effect = [
            self.order_response(),
            HTTPError(
                self.broker.BASE_URL,
                422, "test-secret", {}, None
            ),
        ]

        with self.assertRaises(BrokerError) as ctx:
            self.cancel()

        self.assertNotIn("test-secret", str(ctx.exception))
        self.assertIn("422", str(ctx.exception))
        self.assertEqual(
            self.events()[-1], "CANCEL_HTTP_ERROR"
        )

    def test_timeout_requires_reconciliation(self):
        self.transport.side_effect = [
            self.order_response(),
            TimeoutError(),
        ]

        with self.assertRaises(BrokerError):
            self.cancel()

        self.assertEqual(
            self.events()[-1], "CANCEL_UNCERTAIN"
        )
        self.assertEqual(self.transport.call_count, 2)

    def test_unexpected_response(self):
        self.transport.side_effect = [
            self.order_response(),
            self.cancel_response(200),
        ]

        with self.assertRaises(BrokerError):
            self.cancel()

        self.assertEqual(
            self.events()[-1], "CANCEL_UNCERTAIN"
        )


if __name__ == "__main__":
    unittest.main()
