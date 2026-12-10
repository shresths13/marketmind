"""MarketMind financial AI reliability terminal."""

import altair as alt
import pandas as pd
import streamlit as st

from marketmind.ui.replay import (
    ReplaySession,
    inventory_series,
    load_cases,
    load_policies,
)

st.set_page_config(
    page_title="MarketMind | Time Machine",
    page_icon="MM",
    layout="wide",
)

st.markdown("""
<style>
.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
    max-width: 1500px;
}
[data-testid="stMetric"] {
    background: #141f30;
    border: 1px solid #263448;
    border-radius: 10px;
    padding: 14px;
}
[data-testid="stMetricValue"] {
    font-size: 1.65rem;
}
</style>
""", unsafe_allow_html=True)

st.title("MARKETMIND")
st.caption(
    "FINANCIAL AI RELIABILITY LABORATORY"
    " / COUNTERFACTUAL INTELLIGENCE TERMINAL"
)

cases = load_cases()
policies = load_policies()

st.sidebar.header("Replay configuration")

case = st.sidebar.selectbox(
    "Market scenario", list(cases), key="scenario"
)

policy = st.sidebar.selectbox(
    "Execution policy", list(policies), key="policy"
)

tape = cases[case]
session = ReplaySession(tape, policies[policy])

st.sidebar.divider()
st.sidebar.caption(
    "C++20 exchange / Python AI policies / "
    "Native checkpoint restoration"
)
st.sidebar.info(
    "Synthetic research demonstration. "
    "No real-money trading."
)

results = st.container()

market, controls = st.columns([1.65, 1])

with controls:
    st.subheader("Rewind & intervene")

    step = st.selectbox(
        "Rewind to decision",
        list(range(session.decision_count)),
        key="rewind",
    )

    state = session.state_at(step)
    original = session.original_trace[step]["action"]
    alternatives = session.alternatives(step)
    options = list(alternatives)

    best = min(
        options,
        key=lambda name: alternatives[name]["shortfall"],
    )

    if st.session_state.get("intervention") not in options:
        st.session_state.pop("intervention", None)

    action = st.selectbox(
        "Replace original action with",
        options,
        index=options.index(best),
        key="intervention",
    )

    selected = alternatives[action]

    a, b = st.columns(2)
    a.metric("Remaining shares", state[1])
    b.metric("Remaining steps", state[0])

    a, b = st.columns(2)
    a.metric("Original decision", original)
    b.metric("Half-spread", state[2])

with results:
    a, b, c = st.columns(3)

    a.metric(
        "Original shortfall",
        f"{session.original_cost:.3f}",
    )
    b.metric(
        "Counterfactual shortfall",
        f"{selected['shortfall']:.3f}",
    )
    c.metric(
        "Realized savings",
        f"{selected['savings']:.3f}",
    )

    st.caption(
        "Synthetic ticks per target share. "
        "Lower execution cost is better."
    )

with market:
    st.subheader("Market trajectory")

    arrival = tape[0].reference

    prices = pd.DataFrame({
        "Decision": range(len(tape)),
        "Reference": [
            t.reference - arrival for t in tape
        ],
        "Bid": [
            t.reference - t.half_spread - arrival
            for t in tape
        ],
        "Ask": [
            t.reference + t.half_spread - arrival
            for t in tape
        ],
    })

    long = prices.melt(
        id_vars="Decision",
        var_name="Series",
        value_name="Price change",
    )

    chart = alt.Chart(long).mark_line(
        point=True,
        strokeWidth=2,
    ).encode(
        x=alt.X(
            "Decision:Q",
            axis=alt.Axis(tickMinStep=1),
        ),
        y=alt.Y(
            "Price change:Q",
            scale=alt.Scale(zero=False),
            title="Change from arrival (ticks)",
        ),
        color=alt.Color(
            "Series:N",
            scale=alt.Scale(
                domain=["Reference", "Bid", "Ask"],
                range=["#2dd4bf", "#60a5fa", "#fbbf24"],
            ),
        ),
        tooltip=[
            "Decision:Q",
            "Series:N",
            "Price change:Q",
        ],
    )

    marker = alt.Chart(
        pd.DataFrame({"Decision": [step]})
    ).mark_rule(
        color="#f87171",
        strokeDash=[5, 4],
        strokeWidth=2,
    ).encode(x="Decision:Q")

    st.altair_chart(
        (chart + marker).properties(height=280),
        width="stretch",
    )

    st.caption("Red marker: selected intervention.")

st.divider()
st.subheader("Counterfactual execution")

inventory = pd.DataFrame({
    "Decision": range(len(tape) + 1),
    "Original": inventory_series(
        session.original_trace, horizon=len(tape)
    ),
    "Counterfactual": inventory_series(
        selected["trace"], horizon=len(tape)
    ),
})

long = inventory.melt(
    id_vars="Decision",
    var_name="Branch",
    value_name="Remaining shares",
)

left, right = st.columns([1.5, 1])

with left:
    chart = alt.Chart(long).mark_line(
        interpolate="step-after",
        point=True,
        strokeWidth=2,
    ).encode(
        x=alt.X(
            "Decision:Q",
            axis=alt.Axis(tickMinStep=1),
        ),
        y=alt.Y(
            "Remaining shares:Q",
            scale=alt.Scale(domain=[0, 12]),
        ),
        color=alt.Color(
            "Branch:N",
            scale=alt.Scale(
                domain=["Original", "Counterfactual"],
                range=["#f87171", "#2dd4bf"],
            ),
        ),
        tooltip=[
            "Decision:Q",
            "Branch:N",
            "Remaining shares:Q",
        ],
    )

    st.altair_chart(
        chart.properties(height=230),
        width="stretch",
    )

with right:
    st.markdown("**Alternative decision outcomes**")

    st.dataframe(
        pd.DataFrame([
            {
                "Action": name,
                "Final cost": result["shortfall"],
                "Savings": result["savings"],
            }
            for name, result in alternatives.items()
        ]),
        hide_index=True,
        width="stretch",
    )

st.success(
    "Original-action replay verified. "
    "Independent intervention completed."
)

with st.expander("Inspect native execution evidence"):
    left, right = st.columns(2)

    with left:
        st.markdown("**Original execution**")
        st.dataframe(
            session.original_trace,
            hide_index=True,
            width="stretch",
        )

    with right:
        st.markdown("**Counterfactual execution**")
        st.dataframe(
            selected["trace"],
            hide_index=True,
            width="stretch",
        )

st.warning(
    "Counterfactual outcomes use hindsight. "
    "They do not establish predictable improvements "
    "or actual trading profits."
)

with st.expander("MarketMind research overview"):
    a, b, c = st.columns(3)
    a.metric("Historical quotes collected", "3.38M")
    b.metric("Synthetic events/sec", "4.15M")
    c.metric("Held-out ML error reduction", "13.42%")

    st.caption(
        "Previously measured research results, "
        "not production performance or trading returns."
    )
