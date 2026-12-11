import io
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from marketmind.paper_broker import (
    PaperBroker, BrokerError, NoRedirect
)


class TestPaperBroker(unittest.TestCase):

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
        self.broker = PaperBroker()

    @staticmethod
    def response(data):
        return io.BytesIO(json.dumps(data).encode())

    def test_account(self):
        with patch.object(
            self.broker._opener, "open",
            return_value=self.response({
                "status": "ACTIVE",
                "equity": "100000",
                "account_number": "private",
            }),
        ) as request:
            account = self.broker.account()

        self.assertEqual(account["status"], "ACTIVE")
        self.assertEqual(account["equity"], "100000")
        self.assertNotIn("account_number", account)

        req = request.call_args.args[0]
        self.assertEqual(
            req.full_url,
            "https://paper-api.alpaca.markets/v2/account",
        )
        self.assertEqual(req.get_method(), "GET")
        self.assertEqual(
            request.call_args.kwargs["timeout"], 15
        )

    def test_positions(self):
        data = [{"symbol": "AAPL", "qty": "2"}]
        with patch.object(
            self.broker._opener, "open",
            return_value=self.response(data),
        ) as request:
            self.assertEqual(self.broker.positions(), data)

        self.assertEqual(
            request.call_args.args[0].full_url,
            "https://paper-api.alpaca.markets/v2/positions",
        )

    def test_orders(self):
        with patch.object(
            self.broker._opener, "open",
            return_value=self.response([]),
        ) as request:
            self.assertEqual(self.broker.orders(), [])

        self.assertEqual(
            request.call_args.args[0].full_url,
            "https://paper-api.alpaca.markets/v2/orders?status=all&limit=100",
        )

    def test_snapshot(self):
        with patch.object(
            self.broker._opener, "open",
            side_effect=[
                self.response({"status": "ACTIVE"}),
                self.response([]),
                self.response([]),
            ],
        ):
            result = self.broker.snapshot()

        self.assertEqual(result["environment"], "paper")
        self.assertEqual(result["account"]["status"], "ACTIVE")
        self.assertEqual(result["positions"], [])
        self.assertEqual(result["orders"], [])

    def test_missing_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(BrokerError):
                PaperBroker()

    def test_http_errors_are_sanitized(self):
        for status in (302, 401, 403, 429, 500):
            with self.subTest(status=status):
                error = HTTPError(
                    PaperBroker.BASE_URL,
                    status,
                    "test-secret",
                    {},
                    None,
                )
                with patch.object(
                    self.broker._opener, "open",
                    side_effect=error,
                ):
                    with self.assertRaises(BrokerError) as ctx:
                        self.broker.account()

                self.assertNotIn(
                    "test-secret", str(ctx.exception)
                )
                self.assertIn(str(status), str(ctx.exception))

    def test_network_failure(self):
        with patch.object(
            self.broker._opener, "open",
            side_effect=URLError("connection failed"),
        ):
            with self.assertRaises(BrokerError):
                self.broker.account()

    def test_timeout(self):
        with patch.object(
            self.broker._opener, "open",
            side_effect=TimeoutError(),
        ):
            with self.assertRaises(BrokerError):
                self.broker.account()

    def test_invalid_json(self):
        with patch.object(
            self.broker._opener, "open",
            return_value=io.BytesIO(b"invalid json"),
        ):
            with self.assertRaises(BrokerError):
                self.broker.account()

    def test_redirects_disabled(self):
        self.assertIsNone(
            NoRedirect().redirect_request(
                None, None, 302, "", {},
                "https://example.com"
            )
        )


if __name__ == "__main__":
    unittest.main()
