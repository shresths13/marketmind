"""Interactive paper brokerage monitoring terminal."""

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import streamlit as st

from marketmind.paper_broker import PaperBroker, BrokerError
from marketmind.paper_ledger import ExecutionLedger
from marketmind.paper_controls import render_order_controls


def money(value):
    try:
        amount = Decimal(str(value))
        if amount.is_finite():
            return f"${amount:,.2f}"
    except (InvalidOperation, ValueError):
        pass
    return "Unavailable"


def table_rows(records, fields):
    return [
        {field: record.get(field) for field in fields}
        for record in records
    ]


def render_paper_dashboard():
    st.title("MarketMind | Paper Brokerage")

    st.info(
        "ALPACA PAPER ENVIRONMENT | Virtual capital only. "
        "No real-money execution."
    )

    st.button("Refresh brokerage data", key="paper_refresh")

    try:
        broker = PaperBroker()
        snapshot = broker.snapshot()
    except BrokerError as exc:
        st.error(str(exc))
        return

    account = snapshot["account"]
    positions = snapshot["positions"]
    orders = snapshot["orders"]

    if not isinstance(positions, list) or not isinstance(orders, list):
        st.error("Unexpected brokerage response.")
        return

    st.caption(
        "Broker snapshot retrieved at "
        + datetime.now(timezone.utc).strftime(
            "%Y-%m-%d %H:%M:%S UTC"
        )
    )

    cols = st.columns(4)

    cols[0].metric(
        "Portfolio equity", money(account.get("equity"))
    )
    cols[1].metric(
        "Available cash", money(account.get("cash"))
    )
    cols[2].metric(
        "Buying power", money(account.get("buying_power"))
    )
    cols[3].metric("Open positions", len(positions))

    if (
        account.get("status") == "ACTIVE"
        and account.get("trading_blocked") is False
        and account.get("account_blocked") is False
    ):
        st.success("Broker connected | Account active")
    else:
        st.warning("Account restrictions detected")

    portfolio, orderbook, audit, ticket = st.tabs([
        "Portfolio",
        "Broker orders",
        "Execution audit",
        "Order ticket",
    ])

    with ticket:
        render_order_controls(orders)

    with portfolio:
        st.subheader("Portfolio positions")

        if positions:
            st.dataframe(table_rows(positions, (
                "symbol",
                "qty",
                "avg_entry_price",
                "current_price",
                "market_value",
                "unrealized_pl",
                "unrealized_plpc",
            )), use_container_width=True)
        else:
            st.info("No open positions.")

    with orderbook:
        st.subheader("Recent brokerage orders")

        st.caption(
            "Up to 100 orders retrieved directly from Alpaca."
        )

        if orders:
            st.dataframe(table_rows(orders, (
                "symbol",
                "side",
                "qty",
                "limit_price",
                "filled_qty",
                "status",
                "submitted_at",
                "client_order_id",
            )), use_container_width=True)
        else:
            st.info("No brokerage orders found.")

    with audit:
        st.subheader("Persistent execution audit")

        try:
            ledger = ExecutionLedger()

            with closing(ledger.connect()) as db:
                rows = db.execute(
                    "SELECT client_id FROM orders "
                    "ORDER BY created_at DESC, client_id DESC "
                    "LIMIT 100"
                ).fetchall()

            client_ids = [row[0] for row in rows]

            if not client_ids:
                st.info("No locally recorded order attempts.")
            else:
                selected = st.selectbox(
                    "Select MarketMind order",
                    client_ids,
                    key="paper_audit_order",
                )

                history = ledger.history(selected)

                st.metric("Recorded audit events", len(history))
                st.dataframe(
                    history, use_container_width=True
                )

        except (sqlite3.Error, OSError, BrokerError):
            st.error("Local execution ledger unavailable.")

    st.caption(
        "Broker responses and local audit events are distinct. "
        "A cancellation acknowledgment does not guarantee "
        "final cancellation until reconciled."
    )


if __name__ == "__main__":
    st.set_page_config(
        page_title="MarketMind Paper Brokerage",
        page_icon="📈",
        layout="wide",
    )

    render_paper_dashboard()
