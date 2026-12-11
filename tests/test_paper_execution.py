import io
import tempfile
from pathlib import Path
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from marketmind.paper_execution import (
    PaperExecution, OrderRiskError
)
from marketmind.paper_broker import BrokerError


class TestPaperExecution(unittest.TestCase):

    def setUp(self):
        credentials = patch.dict(
            os.environ,
            {
                "MARKETMIND_PAPER_KEY": "test-key",
                "MARKETMIND_PAPER_SECRET": "test-secret",
            },
            clear=True,
        )
        credentials.start()
        self.addCleanup(credentials.stop)

        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.ledger_path = Path(temporary.name) / "test.sqlite3"
        self.broker = PaperExecution(self.ledger_path)
        self.client_id = self.broker.new_client_order_id()

        account = patch.object(
            self.broker, "account",
            return_value={
                "status": "ACTIVE",
                "trading_blocked": False,
                "account_blocked": False,
                "cash": "100000",
            },
        )
        self.account = account.start()
        self.addCleanup(account.stop)

        transport = patch.object(
            self.broker._opener, "open",
            side_effect=AssertionError("Unexpected HTTP request"),
        )
        self.transport = transport.start()
        self.addCleanup(transport.stop)

    def respond(self, data):
        self.transport.side_effect = None
        self.transport.return_value = io.BytesIO(
            json.dumps(data).encode()
        )

    def submit(self, confirmed=True):
        return self.broker.submit_buy(
            "AAPL", 1, "150.00", self.client_id,
            confirmed=confirmed,
        )

    def accepted_order(self):
        return {
            "id": "test-broker-order",
            "client_order_id": self.client_id,
            "status": "accepted",
        }

    def test_valid_order_preview(self):
        order = self.broker.prepare_order(
            "aapl", 1, "150", self.client_id
        )
        self.assertEqual(order["symbol"], "AAPL")
        self.assertEqual(order["qty"], "1")
        self.assertEqual(order["side"], "buy")
        self.assertEqual(order["type"], "limit")
        self.assertEqual(order["limit_price"], "150.00")
        self.assertFalse(order["extended_hours"])
        self.transport.assert_not_called()

    def test_invalid_orders(self):
        cases = [
            ("AAPL", 0, "150"),
            ("AAPL", -1, "150"),
            ("AAPL", 11, "150"),
            ("AAPL", True, "150"),
            ("AAPL", 1.5, "150"),
            ("AAPL", 10, "500"),
            ("AAPL", 1, "NaN"),
            ("AAPL", 1, "Infinity"),
            ("AAPL", 1, "-1"),
            ("AAPL", 1, "150.001"),
            ("../AAPL", 1, "150"),
        ]
        for symbol, qty, price in cases:
            with self.subTest(symbol=symbol, qty=qty, price=price):
                with self.assertRaises(OrderRiskError):
                    self.broker.prepare_order(
                        symbol, qty, price, self.client_id
                    )

        with self.assertRaises(OrderRiskError):
            self.broker.prepare_order(
                "AAPL", 1, "150", "invalid-id"
            )

        self.transport.assert_not_called()

    def test_confirmation_required(self):
        with self.assertRaises(OrderRiskError):
            self.submit(confirmed=False)
        self.account.assert_not_called()
        self.transport.assert_not_called()

    def test_successful_submission(self):
        self.respond(self.accepted_order())
        result = self.submit()

        self.assertEqual(result["status"], "accepted")

        request = self.transport.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://paper-api.alpaca.markets/v2/orders",
        )
        self.assertEqual(request.get_method(), "POST")

        payload = json.loads(request.data)
        self.assertEqual(
            payload["client_order_id"], self.client_id
        )
        self.assertEqual(payload["limit_price"], "150.00")
        self.transport.assert_called_once()

    def test_duplicate_submission_blocked(self):
        self.respond(self.accepted_order())
        self.submit()

        with self.assertRaises(OrderRiskError):
            self.submit()

        self.transport.assert_called_once()

    def test_blocked_account(self):
        for field, value in (
            ("status", "INACTIVE"),
            ("trading_blocked", True),
            ("account_blocked", True),
        ):
            with self.subTest(field=field):
                original = self.account.return_value.copy()
                self.account.return_value[field] = value

                with self.assertRaises(OrderRiskError):
                    self.submit()

                self.account.return_value = original

        self.transport.assert_not_called()

    def test_insufficient_cash(self):
        self.account.return_value["cash"] = "50"

        with self.assertRaises(OrderRiskError):
            self.submit()

        self.transport.assert_not_called()

    def test_invalid_cash(self):
        for value in ("NaN", "Infinity", None):
            with self.subTest(value=value):
                self.account.return_value["cash"] = value

                with self.assertRaises(OrderRiskError):
                    self.submit()

        self.transport.assert_not_called()

    def test_timeout_requires_reconciliation(self):
        self.transport.side_effect = TimeoutError()

        with self.assertRaises(BrokerError) as ctx:
            self.submit()

        self.assertIn(self.client_id, str(ctx.exception))

        with self.assertRaises(OrderRiskError):
            self.submit()

        self.transport.assert_called_once()

    def test_invalid_broker_response(self):
        self.respond({
            "id": "test-order",
            "client_order_id": "incorrect-id",
        })

        with self.assertRaises(BrokerError):
            self.submit()

        with self.assertRaises(OrderRiskError):
            self.submit()

        self.transport.assert_called_once()

    def test_http_error_sanitized(self):
        self.transport.side_effect = HTTPError(
            self.broker.BASE_URL,
            403,
            "test-secret",
            {},
            None,
        )

        with self.assertRaises(BrokerError) as ctx:
            self.submit()

        self.assertNotIn("test-secret", str(ctx.exception))
        self.assertIn("403", str(ctx.exception))
        self.assertIn(self.client_id, str(ctx.exception))

    def test_order_reconciliation(self):
        self.respond(self.accepted_order())
        result = self.broker.reconcile(self.client_id)

        self.assertEqual(
            result["client_order_id"], self.client_id
        )

        request = self.transport.call_args.args[0]
        self.assertEqual(request.get_method(), "GET")
        self.assertEqual(
            request.full_url,
            "https://paper-api.alpaca.markets/v2/orders:"
            "by_client_order_id?client_order_id="
            + self.client_id,
        )



    def test_persistent_duplicate_after_restart(self):
        self.respond(self.accepted_order())
        self.submit()

        restarted = PaperExecution(self.ledger_path)

        with patch.object(
            restarted, "account",
            return_value=self.account.return_value,
        ), patch.object(
            restarted._opener, "open",
            side_effect=AssertionError("Duplicate reached broker"),
        ) as transport:
            with self.assertRaises(OrderRiskError):
                restarted.submit_buy(
                    "AAPL", 1, "150.00", self.client_id,
                    confirmed=True,
                )

            transport.assert_not_called()

    def test_successful_order_audit(self):
        self.respond(self.accepted_order())
        self.submit()

        history = self.broker.ledger.history(self.client_id)
        self.assertEqual(
            [event["event_type"] for event in history],
            ["ATTEMPTED", "BROKER_RESPONSE"],
        )
        self.assertEqual(
            history[-1]["detail"]["status"], "accepted"
        )

    def test_uncertain_order_audit(self):
        self.transport.side_effect = TimeoutError()

        with self.assertRaises(BrokerError):
            self.submit()

        history = self.broker.ledger.history(self.client_id)
        self.assertEqual(
            [event["event_type"] for event in history],
            ["ATTEMPTED", "UNCERTAIN"],
        )

    def test_reconciliation_audit(self):
        self.transport.side_effect = TimeoutError()

        with self.assertRaises(BrokerError):
            self.submit()

        self.respond(self.accepted_order())
        self.broker.reconcile(self.client_id)

        history = self.broker.ledger.history(self.client_id)
        self.assertEqual(
            [event["event_type"] for event in history],
            ["ATTEMPTED", "UNCERTAIN", "RECONCILED"],
        )


if __name__ == "__main__":
    unittest.main()
