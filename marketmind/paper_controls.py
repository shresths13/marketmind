"""Explicitly confirmed paper order management."""

import os
import sqlite3
from contextlib import closing
from decimal import Decimal

import streamlit as st

from marketmind.paper_execution import (
    PaperExecution, OrderRiskError
)
from marketmind.paper_broker import BrokerError


def render_order_controls(orders):
    st.subheader("Paper order ticket")

    enabled = os.getenv(
        "MARKETMIND_ENABLE_PAPER_ORDERS"
    ) == "1"

    st.caption(
        "Whole-share limit buys only | "
        "Maximum 10 shares and $1,000 per order"
    )

    if not enabled:
        st.info(
            "Read-only mode. Order execution must "
            "be explicitly enabled at startup."
        )

    try:
        broker = PaperExecution()
    except (BrokerError, sqlite3.Error, OSError):
        st.error("Paper execution backend unavailable.")
        return

    state = st.session_state
    preview_key = "mm_paper_preview"
    notice_key = "mm_paper_notice"

    notice = state.get(notice_key)
    if notice:
        level, message = notice
        if level == "error":
            st.error(message)
        else:
            st.info(message)

    preview = state.get(preview_key)

    if preview is None:
        with st.form("mm_order_ticket"):
            symbol = st.text_input("Stock symbol")

            quantity = st.number_input(
                "Quantity",
                min_value=1,
                max_value=10,
                value=1,
                step=1,
            )

            price = st.text_input(
                "Limit price (USD)"
            )

            if st.form_submit_button("Preview order"):
                try:
                    state[preview_key] = broker.prepare_order(
                        symbol,
                        int(quantity),
                        price,
                        broker.new_client_order_id(),
                    )
                    state.pop(notice_key, None)
                    st.rerun()

                except OrderRiskError as exc:
                    st.error(str(exc))

    else:
        notional = (
            Decimal(preview["limit_price"])
            * int(preview["qty"])
        )

        st.subheader("Review your paper order")

        cols = st.columns(3)
        cols[0].metric("Symbol", preview["symbol"])
        cols[1].metric("Shares", preview["qty"])
        cols[2].metric(
            "Limit notional", f"${notional:,.2f}"
        )

        st.json(preview)

        st.warning(
            "This submits a virtual limit order "
            "to Alpaca Paper Trading."
        )

        confirm, discard = st.columns(2)

        if confirm.button(
            "Confirm paper order",
            disabled=not enabled,
            key="mm_submit_order",
        ):
            state.pop(preview_key, None)

            try:
                result = broker.submit_buy(
                    preview["symbol"],
                    int(preview["qty"]),
                    preview["limit_price"],
                    preview["client_order_id"],
                    confirmed=True,
                )

                state[notice_key] = (
                    "info",
                    "Broker status: "
                    + str(result.get("status"))
                    + " | "
                    + preview["client_order_id"],
                )

            except (BrokerError, OrderRiskError) as exc:
                state[notice_key] = (
                    "error",
                    str(exc) + " | Do not blindly retry.",
                )

            except (sqlite3.Error, OSError):
                state[notice_key] = (
                    "error",
                    "Execution outcome unavailable. Reconcile "
                    + preview["client_order_id"],
                )

            st.rerun()

        if discard.button("Discard preview"):
            state.pop(preview_key, None)
            st.rerun()

    st.divider()
    st.subheader("Manage recorded orders")

    try:
        with closing(broker.ledger.connect()) as db:
            rows = db.execute(
                "SELECT client_id FROM orders "
                "ORDER BY created_at DESC, client_id DESC "
                "LIMIT 100"
            ).fetchall()

    except sqlite3.Error:
        st.error("Execution ledger unavailable.")
        return

    ids = [row[0] for row in rows]

    if not ids:
        st.info("No locally recorded orders.")
        return

    selected = st.selectbox(
        "MarketMind order",
        ids,
        key="mm_manage_order",
    )

    indexed = {
        order.get("client_order_id"): order
        for order in orders
    }

    current = indexed.get(selected, {})
    status = current.get("status", "Unknown")

    st.write("Broker snapshot status:", status)
    st.caption(selected)

    reconcile, cancel = st.columns(2)

    if reconcile.button("Reconcile broker status"):
        try:
            result = broker.reconcile(selected)
            state[notice_key] = (
                "info",
                "Reconciled status: "
                + str(result.get("status"))
                + " | " + selected,
            )
        except BrokerError as exc:
            state[notice_key] = ("error", str(exc))

        st.rerun()

    cancellable = status in (
        "new", "accepted", "pending_new",
        "partially_filled",
    )

    if cancel.button(
        "Confirm cancellation",
        disabled=not enabled or not cancellable,
    ):
        try:
            broker.cancel_order(
                selected, confirmed=True
            )
            state[notice_key] = (
                "info",
                "Cancellation request accepted. "
                "Reconcile to verify final status.",
            )

        except (BrokerError, OrderRiskError) as exc:
            state[notice_key] = (
                "error", str(exc)
            )

        st.rerun()
