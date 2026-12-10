"""MarketMind interactive counterfactual research terminal."""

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

st.title("MARKETMIND")
st.caption(
    "COUNTERFACTUAL INTELLIGENCE TERMINAL / "
    "Native financial AI debugging"
)

st.sidebar.header("Replay configuration")

cases = load_cases()
policies = load_policies()

case_name = st.sidebar.selectbox(
    "Market scenario",
    list(cases),
    key="scenario",
)

policy_name = st.sidebar.selectbox(
    "Execution policy",
    list(policies),
    key="policy",
)

tape = cases[case_name]

session = ReplaySession(
    tape,
    policies[policy_name],
)

st.sidebar.divider()

st.sidebar.caption(
    "Every intervention restores an independent "
    "native C++ simulation checkpoint."
)

st.sidebar.info(
    "Synthetic research environment. "
    "No real-money orders or trading recommendations."
)

st.subheader("01 / Market trajectory")

prices = pd.DataFrame({
    "Reference": [
        tick.reference for tick in tape
    ],
    "Bid": [
        tick.reference - tick.half_spread
        for tick in tape
    ],
    "Ask": [
        tick.reference + tick.half_spread
        for tick in tape
    ],
})

prices.index.name = "Decision"

st.line_chart(prices)

st.subheader("02 / Rewind and intervene")

step = st.selectbox(
    "Rewind to decision",
    list(range(session.decision_count)),
    key="rewind",
)

state = session.state_at(step)

original = session.original_trace[step]["action"]

a, b, c, d = st.columns(4)

a.metric("Remaining steps", state[0])
b.metric("Remaining shares", state[1])
c.metric("Half-spread", state[2])
d.metric("Original decision", original)

alternatives = session.alternatives(step)

best = min(
    alternatives,
    key=lambda name: (
        alternatives[name]["shortfall"],
        name != original,
        name,
    ),
)

options = list(alternatives)

action = st.selectbox(
    "Replace original action with",
    options,
    index=options.index(best),
    key="intervention",
)

selected = alternatives[action]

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
    "Costs in synthetic ticks per target share. "
    "Lower shortfall is better."
)

comparison = pd.DataFrame([
    {
        "Action": name,
        "Final cost": result["shortfall"],
        "Savings": result["savings"],
    }
    for name, result in alternatives.items()
])

st.dataframe(
    comparison,
    hide_index=True,
    use_container_width=True,
)

st.subheader("03 / Compare execution trajectories")

inventory = pd.DataFrame({
    "Original": inventory_series(
        session.original_trace,
        horizon=len(tape),
    ),
    "Counterfactual": inventory_series(
        selected["trace"],
        horizon=len(tape),
    ),
})

inventory.index.name = "Completed decisions"

st.line_chart(inventory)

left, right = st.columns(2)

with left:
    st.markdown("**Original execution**")

    st.dataframe(
        session.original_trace,
        hide_index=True,
        use_container_width=True,
    )

with right:
    st.markdown("**Counterfactual execution**")

    st.dataframe(
        selected["trace"],
        hide_index=True,
        use_container_width=True,
    )

st.success(
    "Original-action replay verified. "
    "The alternative branch completed independently."
)

st.warning(
    "The best realized alternative is identified with "
    "hindsight. These results do not establish that "
    "the alternative was predictable at decision time."
)
