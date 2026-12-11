"""Unified MarketMind research and brokerage terminal."""

import streamlit as st

research = st.Page(
    "app.py",
    title="Research & Simulation",
    icon="📊",
    default=True,
)

brokerage = st.Page(
    "../paper_dashboard.py",
    title="Paper Brokerage",
    icon="💼",
    url_path="brokerage",
)

page = st.navigation([research, brokerage])

st.set_page_config(
    page_title="MarketMind",
    page_icon="📈",
    layout="wide",
)

page.run()
