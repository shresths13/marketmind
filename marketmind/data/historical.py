"""Validated and versioned historical stock bar datasets."""

from copy import deepcopy
import hashlib
import json
import os
import re
import tempfile
import time

from decimal import Decimal
from pathlib import Path
from urllib.parse import urlencode

from .journal import canonical_json, timestamp_ns
from .providers import fetch_json


ENDPOINT = "https://data.alpaca.markets/v2/stocks/bars"


def validate_bar(bar):
    timestamp_ns(bar["t"])

    prices = {
        field: Decimal(str(bar[field]))
        for field in ("o", "h", "l", "c")
    }

    if any(
        not value.is_finite() or value <= 0
        for value in prices.values()
    ):
        raise ValueError("Invalid OHLC price")

    if not (
        prices["l"] <= prices["o"] <= prices["h"]
        and prices["l"] <= prices["c"] <= prices["h"]
    ):
        raise ValueError("Inconsistent OHLC values")

    for field in ("v", "n"):
        if type(bar[field]) is not int or bar[field] < 0:
            raise ValueError("Invalid volume or trade count")

    if bar.get("vw") is not None:
        vwap = Decimal(str(bar["vw"]))

        if not vwap.is_finite() or vwap <= 0:
            raise ValueError("Invalid VWAP")

    return bar


def download_bars(
    symbols,
    start,
    end,
    key,
    secret,
    timeframe="1Day",
    adjustment="raw",
    max_pages=100,
    fetcher=fetch_json,
    sleeper=time.sleep,
):
    symbols = sorted(set(
        symbol.strip().upper()
        for symbol in symbols
    ))

    if not 1 <= len(symbols) <= 10:
        raise ValueError("Invalid symbol count")

    if not all(
        re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", s)
        for s in symbols
    ):
        raise ValueError("Invalid stock symbol")

    if timeframe not in {"1Day", "5Min", "1Min"}:
        raise ValueError("Unsupported timeframe")

    if adjustment not in {"raw", "split"}:
        raise ValueError("Unsupported price adjustment")

    start_ns = timestamp_ns(start)
    end_ns = timestamp_ns(end)

    if not start_ns < end_ns < time.time_ns():
        raise ValueError("Invalid historical interval")

    if not key or not secret:
        raise ValueError("Missing credentials")

    if not 1 <= max_pages <= 1000:
        raise ValueError("Invalid pagination budget")

    parameters = {
        "symbols": ",".join(symbols),
        "timeframe": timeframe,
        "start": start,
        "end": end,
        "feed": "iex",
        "adjustment": adjustment,
        "asof": "-",
        "currency": "USD",
        "sort": "asc",
        "limit": 1000,
    }

    headers = {
        "APCA-API-KEY-ID": key,
        "APCA-API-SECRET-KEY": secret,
    }

    records = {}
    page_tokens = set()
    token = None
    duplicates = 0
    observation_times = []

    for page in range(1, max_pages + 1):
        query = dict(parameters)

        if token is not None:
            query["page_token"] = token

        document, observed_ns = fetcher(
            ENDPOINT + "?" + urlencode(query),
            headers,
        )

        observation_times.append(observed_ns)

        bars = document.get("bars")

        if not isinstance(bars, dict):
            raise ValueError("Malformed historical response")

        for symbol, items in bars.items():
            if symbol not in symbols:
                raise ValueError("Unexpected symbol")

            if not isinstance(items, list):
                raise ValueError("Malformed bar collection")

            for bar in items:
                validate_bar(bar)

                ns = timestamp_ns(bar["t"])

                if not start_ns <= ns <= end_ns:
                    raise ValueError("Bar outside requested interval")

                identity = (symbol, ns)

                row = {
                    "symbol": symbol,
                    "timestamp_ns": ns,
                    "bar": deepcopy(bar),
                }

                previous = records.get(identity)

                if previous is not None:
                    if canonical_json(previous) != canonical_json(row):
                        raise ValueError("Conflicting duplicate bar")

                    duplicates += 1

                else:
                    records[identity] = row

        token = document.get("next_page_token")

        if token is None:
            break

        if (
            not isinstance(token, str)
            or not token
            or token in page_tokens
        ):
            raise ValueError("Invalid pagination token")

        page_tokens.add(token)
        sleeper(0.25)

    else:
        raise RuntimeError("Pagination budget exhausted")

    rows = [
        records[key]
        for key in sorted(records)
    ]

    counts = {
        symbol: sum(
            row["symbol"] == symbol
            for row in rows
        )
        for symbol in symbols
    }

    if any(count == 0 for count in counts.values()):
        raise ValueError("Missing data for requested symbol")

    content = {
        "schema_version": 1,
        "provider": "alpaca",
        "endpoint": ENDPOINT,
        "request": parameters,
        "records": rows,
    }

    digest = hashlib.sha256(
        canonical_json(content).encode("utf-8")
    ).hexdigest()

    return {
        **content,
        "content_sha256": digest,
        "collection": {
            "first_observed_ns": min(observation_times),
            "last_observed_ns": max(observation_times),
            "pages": page,
            "duplicates": duplicates,
            "counts": counts,
            "mode": "historical_backfill",
        },
    }


def verify_dataset(dataset):
    content = {
        key: dataset[key]
        for key in (
            "schema_version",
            "provider",
            "endpoint",
            "request",
            "records",
        )
    }

    expected = hashlib.sha256(
        canonical_json(content).encode("utf-8")
    ).hexdigest()

    if expected != dataset["content_sha256"]:
        raise ValueError("Dataset integrity mismatch")

    return True


def save_dataset(dataset, directory):
    verify_dataset(dataset)

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)

    digest = dataset["content_sha256"]

    target = directory / (
        f"historical-{digest[:16]}-"
        f"{dataset['collection']['last_observed_ns']}.json"
    )

    temporary = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=directory,
            delete=False,
        ) as file:

            temporary = Path(file.name)

            json.dump(
                dataset,
                file,
                ensure_ascii=False,
                allow_nan=False,
                separators=(",", ":"),
            )

            file.write("\n")
            file.flush()
            os.fsync(file.fileno())

        os.replace(temporary, target)

    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

    return target
