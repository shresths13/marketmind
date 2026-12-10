"""Read-only adapters for external financial data providers."""

import json
import re
import time

from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import (
    HTTPRedirectHandler,
    Request,
    build_opener,
)

from .journal import FinancialEvent


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_json(url, headers):
    """Read one bounded response without logging credentials."""

    request = Request(
        url,
        headers={"Accept": "application/json", **headers},
    )

    opener = build_opener(NoRedirect())

    try:
        with opener.open(request, timeout=20) as response:
            raw = response.read(16_000_001)
            observed_ns = time.time_ns()

    except HTTPError as error:
        raise RuntimeError(
            f"Provider returned HTTP {error.code}"
        ) from None

    if len(raw) > 16_000_000:
        raise ValueError("Provider response exceeds size limit")

    # Preserve decimal price representations as strings.
    document = json.loads(raw, parse_float=str)

    return document, observed_ns


def parse_sec_filings(document, cik, observed_ns, limit=20):
    recent = document["filings"]["recent"]

    columns = (
        "form",
        "accessionNumber",
        "filingDate",
        "reportDate",
        "acceptanceDateTime",
        "primaryDocument",
    )

    count = len(recent["form"])

    if any(len(recent[key]) != count for key in columns):
        raise ValueError("Misaligned SEC filing arrays")

    events = []

    for index in range(count):
        form = recent["form"][index]

        if form not in {
            "4", "4/A", "8-K", "8-K/A",
            "10-K", "10-Q",
        }:
            continue

        payload = {
            key: recent[key][index]
            for key in columns
        }

        payload["entity_cik"] = cik

        events.append(FinancialEvent(
            source="sec_edgar",
            instrument=f"CIK:{cik}",
            kind=f"filing:{form}",
            source_time=payload["acceptanceDateTime"],
            observed_ns=observed_ns,
            payload=payload,
        ))

        if len(events) >= limit:
            break

    return events


def fetch_sec_filings(cik, user_agent, limit=20):
    if not 0 < cik <= 9_999_999_999:
        raise ValueError("Invalid CIK")

    if not 1 <= limit <= 100:
        raise ValueError("Limit must be between 1 and 100")

    if "@" not in user_agent:
        raise ValueError("SEC user agent requires contact details")

    normalized = f"{cik:010d}"

    url = (
        "https://data.sec.gov/submissions/"
        f"CIK{normalized}.json"
    )

    document, observed_ns = fetch_json(
        url,
        {"User-Agent": user_agent},
    )

    return parse_sec_filings(
        document, normalized, observed_ns, limit
    )


def parse_alpaca_trades(document, observed_ns):
    events = []

    for symbol, trade in document["trades"].items():
        if not isinstance(trade, dict):
            raise ValueError("Malformed trade record")

        events.append(FinancialEvent(
            source="alpaca_iex",
            instrument=symbol,
            kind="trade",
            source_time=trade["t"],
            observed_ns=observed_ns,
            payload=trade,
        ))

    return events


def fetch_latest_trades(symbols, key, secret):
    symbols = list(dict.fromkeys(
        symbol.strip().upper() for symbol in symbols
    ))

    if not 1 <= len(symbols) <= 10:
        raise ValueError("Specify between 1 and 10 symbols")

    if not all(
        re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", symbol)
        for symbol in symbols
    ):
        raise ValueError("Invalid stock symbol")

    if not key or not secret:
        raise ValueError("Missing Alpaca credentials")

    query = urlencode({
        "symbols": ",".join(symbols),
        "feed": "iex",
    })

    document, observed_ns = fetch_json(
        "https://data.alpaca.markets/v2/stocks/"
        f"trades/latest?{query}",
        {
            "APCA-API-KEY-ID": key,
            "APCA-API-SECRET-KEY": secret,
        },
    )

    events = parse_alpaca_trades(document, observed_ns)

    if any(e.instrument not in symbols for e in events):
        raise ValueError("Unexpected instrument in response")

    return events
