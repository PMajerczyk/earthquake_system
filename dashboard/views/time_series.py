"""Time-series analysis view."""
from __future__ import annotations

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from dashboard.data_loader import load_aggregated, load_events


def _energy_joules(magnitude):
    """Gutenberg-Richter radiated-energy estimate: log10(E) = 1.5*M + 4.8."""
    return np.power(10.0, 1.5 * magnitude + 4.8)


def render(Session, filters: dict) -> None:
    st.subheader("Time Series")

    agg = load_aggregated(Session, filters)
    if agg.empty:
        st.info("No events match the current filters.")
        return

    # Bar of count-per-bucket + average-magnitude line on a secondary axis.
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(x=agg["bucket"], y=agg["count"], name="Event count", marker_color="#4C78A8"),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            x=agg["bucket"],
            y=agg["avg_magnitude"],
            name="Avg magnitude",
            mode="lines+markers",
            line=dict(color="#E45756"),
        ),
        secondary_y=True,
    )
    fig.update_layout(
        title="Events per bucket and average magnitude",
        xaxis_title="Time bucket",
        legend=dict(orientation="h"),
        height=420,
    )
    fig.update_yaxes(title_text="Event count", secondary_y=False)
    fig.update_yaxes(title_text="Avg magnitude", secondary_y=True)
    st.plotly_chart(fig, use_container_width=True)

    # Cumulative count and cumulative energy from the raw events.
    events = load_events(Session, filters)
    if not events.empty:
        events = events.sort_values("time")
        events["cum_count"] = range(1, len(events) + 1)
        mags = events["magnitude"].fillna(0.0)
        events["cum_energy"] = _energy_joules(mags).cumsum()

        cfig = make_subplots(specs=[[{"secondary_y": True}]])
        cfig.add_trace(
            go.Scatter(x=events["time"], y=events["cum_count"], name="Cumulative count",
                       line=dict(color="#54A24B")),
            secondary_y=False,
        )
        cfig.add_trace(
            go.Scatter(x=events["time"], y=events["cum_energy"], name="Cumulative energy (J)",
                       line=dict(color="#B279A2")),
            secondary_y=True,
        )
        cfig.update_layout(title="Cumulative count and radiated energy", height=380,
                           legend=dict(orientation="h"))
        cfig.update_yaxes(title_text="Cumulative count", secondary_y=False)
        cfig.update_yaxes(title_text="Cumulative energy (J)", secondary_y=True)
        st.plotly_chart(cfig, use_container_width=True)

    with st.expander("Show aggregated data table"):
        st.dataframe(agg, use_container_width=True)
