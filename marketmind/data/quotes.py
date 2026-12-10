"""Historical quote collection and causal minute sampling."""

import math
import time

from bisect import bisect_left
from decimal import Decimal
from urllib.parse import urlencode

from .journal import timestamp_ns
from .providers import fetch_json


ENDPOINT = "https://data.alpaca.markets/v2/stocks/quotes"

SECOND = 1_000_000_000
MINUTE = 60 * SECOND


def download_quotes(
    symbols, start, end, key, secret,
    fetcher=fetch_json,
    sleeper=time.sleep,
    max_pages=200,
):
    symbols = sorted(set(symbols))

    if not symbols or not key or not secret:
        raise ValueError("Missing request parameters")

    start_ns = timestamp_ns(start)
    end_ns = timestamp_ns(end)

    if start_ns >= end_ns:
        raise ValueError("Invalid quote interval")

    parameters = {
        "symbols": ",".join(symbols),
        "start": start,
        "end": end,
        "feed": "iex",
        "sort": "asc",
        "limit": 10000,
    }

    headers = {
        "APCA-API-KEY-ID": key,
        "APCA-API-SECRET-KEY": secret,
    }

    records = {symbol: [] for symbol in symbols}

    tokens = set()
    token = None
    observed = []

    for page in range(1, max_pages + 1):
        query = dict(parameters)

        if token is not None:
            query["page_token"] = token

        document, observed_ns = fetcher(
            ENDPOINT + "?" + urlencode(query),
            headers,
        )

        observed.append(observed_ns)

        quotes = document.get("quotes")

        if not isinstance(quotes, dict):
            raise ValueError("Malformed quote response")

        for symbol, rows in quotes.items():
            if symbol not in records:
                raise ValueError("Unexpected symbol")

            if not isinstance(rows, list):
                raise ValueError("Malformed quote list")

            for row in rows:
                ns = timestamp_ns(row["t"])

                if not start_ns <= ns <= end_ns:
                    raise ValueError("Quote outside interval")

                records[symbol].append(dict(row))

        token = document.get("next_page_token")

        if token is None:
            break

        if (
            not isinstance(token, str)
            or not token
            or token in tokens
        ):
            raise ValueError("Invalid pagination token")

        tokens.add(token)
        sleeper(0.25)

    else:
        raise RuntimeError("Quote pagination budget exhausted")

    for rows in records.values():
        rows.sort(key=lambda row: timestamp_ns(row["t"]))

    return {
        "schema_version": 1,
        "provider": "alpaca",
        "endpoint": ENDPOINT,
        "request": parameters,
        "pages": page,
        "observed_ns": max(observed),
        "quotes": records,
    }


def quote_values(row):
    bid = Decimal(str(row["bp"]))
    ask = Decimal(str(row["ap"]))

    if (
        not bid.is_finite()
        or not ask.is_finite()
        or bid <= 0
        or ask <= bid
    ):
        return None

    bid_size = row["bs"]
    ask_size = row["as"]

    if (
        type(bid_size) is not int
        or type(ask_size) is not int
        or bid_size <= 0
        or ask_size <= 0
    ):
        return None

    midpoint = (bid + ask) / 2

    spread_bp = (
        (ask - bid) / midpoint * Decimal(10000)
    )

    return {
        "bid": float(bid),
        "ask": float(ask),
        "midpoint": float(midpoint),
        "spread_bp": float(spread_bp),
        "bid_size_raw": bid_size,
        "ask_size_raw": ask_size,
    }


def sample_quotes(
    rows, cutoffs, max_age_ns=30 * SECOND,
):
    """Use only the latest quote strictly before each cutoff."""

    if max_age_ns <= 0:
        raise ValueError("Invalid freshness threshold")

    ordered = sorted(
        rows,
        key=lambda row: timestamp_ns(row["t"]),
    )

    timestamps = [
        timestamp_ns(row["t"])
        for row in ordered
    ]

    samples = []

    for cutoff in cutoffs:
        index = bisect_left(timestamps, cutoff) - 1

        sample = {"decision_ns": cutoff}

        if index < 0:
            sample["status"] = "missing"

        else:
            quote = ordered[index]
            age = cutoff - timestamps[index]

            sample["quote_ns"] = timestamps[index]
            sample["age_ns"] = age

            if age > max_age_ns:
                sample["status"] = "stale"

            else:
                values = quote_values(quote)

                if values is None:
                    sample["status"] = "invalid"

                else:
                    sample["status"] = "valid"
                    sample.update(values)

        samples.append(sample)

    return samples
