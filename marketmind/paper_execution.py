"""Controlled paper-only order execution."""

import json
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
from urllib.request import Request
from urllib.error import HTTPError, URLError
from uuid import uuid4

from marketmind.paper_broker import PaperBroker, BrokerError
from marketmind.paper_ledger import ExecutionLedger


class OrderRiskError(ValueError):
    """Order rejected by local risk controls."""


class PaperExecution(PaperBroker):
    MAX_QUANTITY = 10
    MAX_NOTIONAL = Decimal("1000.00")

    def __init__(self, ledger_path=None):
        super().__init__()
        self.ledger = ExecutionLedger(ledger_path)
        self._attempted = set()

    @staticmethod
    def new_client_order_id():
        return "mm-" + uuid4().hex

    @staticmethod
    def validate_client_id(client_id):
        if not isinstance(client_id, str) or not re.fullmatch(
            r"mm-[a-f0-9]{32}", client_id
        ):
            raise OrderRiskError("Invalid client order ID")

    def prepare_order(
        self, symbol, quantity, limit_price, client_id
    ):
        symbol = str(symbol).strip().upper()

        if not re.fullmatch(r"[A-Z]{1,5}", symbol):
            raise OrderRiskError("Invalid stock symbol")

        if type(quantity) is not int:
            raise OrderRiskError("Whole shares required")

        if not 1 <= quantity <= self.MAX_QUANTITY:
            raise OrderRiskError("Quantity limit exceeded")

        try:
            price = Decimal(str(limit_price))
            if (
                not price.is_finite()
                or price < Decimal("1")
                or price > self.MAX_NOTIONAL
                or price != price.quantize(Decimal("0.01"))
            ):
                raise OrderRiskError("Invalid limit price")
        except InvalidOperation:
            raise OrderRiskError("Invalid limit price") from None

        if price * quantity > self.MAX_NOTIONAL:
            raise OrderRiskError("Notional limit exceeded")

        self.validate_client_id(client_id)

        return {
            "symbol": symbol,
            "qty": str(quantity),
            "side": "buy",
            "type": "limit",
            "time_in_force": "day",
            "limit_price": format(price, ".2f"),
            "extended_hours": False,
            "client_order_id": client_id,
        }

    def submit_buy(
        self, symbol, quantity, limit_price,
        client_id, *, confirmed=False
    ):
        payload = self.prepare_order(
            symbol, quantity, limit_price, client_id
        )

        if confirmed is not True:
            raise OrderRiskError("Explicit confirmation required")

        if client_id in self._attempted:
            raise OrderRiskError(
                "Order already attempted; reconcile status first"
            )

        account = self.account()

        if (
            account.get("status") != "ACTIVE"
            or account.get("trading_blocked") is not False
            or account.get("account_blocked") is not False
        ):
            raise OrderRiskError("Account unavailable for trading")

        cost = Decimal(payload["limit_price"]) * quantity
        try:
            cash = Decimal(str(account["cash"]))
        except (KeyError, InvalidOperation):
            raise OrderRiskError("Invalid account cash") from None

        if not cash.is_finite() or cost > cash:
            raise OrderRiskError("Insufficient available cash")

        request = Request(
            "https://paper-api.alpaca.markets/v2/orders",
            data=json.dumps(payload).encode(),
            headers={
                **self._headers,
                "Content-Type": "application/json",
            },
            method="POST",
        )

        if not self.ledger.claim(payload):
            raise OrderRiskError(
                "Persistent duplicate order blocked; reconcile first"
            )

        self._attempted.add(client_id)

        try:
            with self._opener.open(
                request, timeout=15
            ) as response:
                result = json.load(response)

            if (
                not isinstance(result, dict)
                or result.get("client_order_id") != client_id
                or not result.get("id")
            ):
                raise ValueError("Unexpected order response")

            self.ledger.record(client_id, "BROKER_RESPONSE", {
                "broker_id": result["id"],
                "status": result.get("status"),
            })
            return result

        except HTTPError as exc:
            self.ledger.record(client_id, "HTTP_ERROR", {
                "status_code": exc.code,
            })
            raise BrokerError(
                f"Order HTTP {exc.code}; reconcile {client_id}"
            ) from None

        except (URLError, TimeoutError, ValueError):
            self.ledger.record(client_id, "UNCERTAIN")
            raise BrokerError(
                f"Order outcome uncertain; reconcile {client_id}"
            ) from None

    def reconcile(self, client_id):
        self.validate_client_id(client_id)
        query = urlencode({"client_order_id": client_id})
        result = self._get("/v2/orders:by_client_order_id?" + query)
        if not isinstance(result, dict) or (
            result.get("client_order_id") != client_id
        ):
            raise BrokerError("Invalid reconciliation response")
        self.ledger.record(client_id, "RECONCILED", {
            "broker_id": result.get("id"),
            "status": result.get("status"),
        })
        return result


    def cancel_order(self, client_id, *, confirmed=False):
        from uuid import UUID

        self.validate_client_id(client_id)

        if confirmed is not True:
            raise OrderRiskError("Explicit cancellation confirmation required")

        if not self.ledger.history(client_id):
            raise OrderRiskError("Order not owned by local ledger")

        order = self.reconcile(client_id)

        if order.get("status") not in (
            "new", "accepted", "pending_new",
            "partially_filled",
        ):
            raise OrderRiskError(
                "Order is not in a supported cancellable state"
            )

        try:
            broker_id = str(UUID(str(order.get("id"))))
        except (ValueError, TypeError):
            raise BrokerError("Invalid broker order ID") from None

        if not self.ledger.claim_cancellation(client_id, broker_id):
            raise OrderRiskError(
                "Cancellation already attempted; reconcile first"
            )

        request = Request(
            "https://paper-api.alpaca.markets/v2/orders/" + broker_id,
            headers=self._headers,
            method="DELETE",
        )

        try:
            with self._opener.open(
                request, timeout=15
            ) as response:
                if response.getcode() != 204:
                    raise ValueError("Unexpected cancellation response")

        except HTTPError as exc:
            self.ledger.record(client_id, "CANCEL_HTTP_ERROR", {
                "status_code": exc.code,
            })
            raise BrokerError(
                f"Cancellation HTTP {exc.code}; reconcile {client_id}"
            ) from None

        except (OSError, ValueError):
            self.ledger.record(client_id, "CANCEL_UNCERTAIN")
            raise BrokerError(
                f"Cancellation outcome uncertain; reconcile {client_id}"
            ) from None

        self.ledger.record(client_id, "CANCEL_REQUEST_ACCEPTED")

        return {
            "client_order_id": client_id,
            "broker_id": broker_id,
            "status": "cancel_request_accepted",
            "reconciliation_required": True,
        }
