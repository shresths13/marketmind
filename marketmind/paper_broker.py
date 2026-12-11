"""Paper-only Alpaca brokerage adapter."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import (
    Request, build_opener, HTTPRedirectHandler
)


class BrokerError(RuntimeError):
    """Sanitized brokerage communication failure."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class PaperBroker:
    BASE_URL = "https://paper-api.alpaca.markets"

    def __init__(self):
        key = os.getenv("MARKETMIND_PAPER_KEY")
        secret = os.getenv("MARKETMIND_PAPER_SECRET")

        if not key or not secret:
            raise BrokerError("Missing paper credentials")

        self._headers = {
            "APCA-API-KEY-ID": key,
            "APCA-API-SECRET-KEY": secret,
            "Accept": "application/json",
        }
        self._opener = build_opener(NoRedirect())

    def _get(self, path):
        request = Request(
            self.BASE_URL + path,
            headers=self._headers,
            method="GET",
        )

        try:
            with self._opener.open(
                request, timeout=15
            ) as response:
                return json.load(response)
        except HTTPError as exc:
            raise BrokerError(
                f"Broker HTTP error: {exc.code}"
            ) from None
        except (URLError, TimeoutError):
            raise BrokerError(
                "Broker connection failed"
            ) from None
        except (ValueError, UnicodeError):
            raise BrokerError(
                "Invalid broker response"
            ) from None

    def account(self):
        data = self._get("/v2/account")
        return {
            field: data.get(field)
            for field in (
                "status", "equity", "cash",
                "buying_power", "portfolio_value",
                "trading_blocked", "account_blocked",
            )
        }

    def positions(self):
        return self._get("/v2/positions")

    def orders(self):
        return self._get(
            "/v2/orders?status=all&limit=100"
        )

    def snapshot(self):
        return {
            "environment": "paper",
            "account": self.account(),
            "positions": self.positions(),
            "orders": self.orders(),
        }
