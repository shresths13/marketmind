"""Controlled paper-only order execution."""

import json
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
from urllib.request import Request
from urllib.error import HTTPError, URLError
from uuid import uuid4

from marketmind.paper_broker import PaperBroker, BrokerError


class OrderRiskError(ValueError):
    """Order rejected by local risk controls."""


class PaperExecution(PaperBroker):
    MAX_QUANTITY = 10
    MAX_NOTIONAL = Decimal("1000.00")

    def __init__(self):
        super().__init__()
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

            return result

        except HTTPError as exc:
            raise BrokerError(
                f"Order HTTP {exc.code}; reconcile {client_id}"
            ) from None

        except (URLError, TimeoutError, ValueError):
            raise BrokerError(
                f"Order outcome uncertain; reconcile {client_id}"
            ) from None

    def reconcile(self, client_id):
        self.validate_client_id(client_id)
        query = urlencode({"client_order_id": client_id})
        return self._get("/v2/orders:by_client_order_id?" + query)
