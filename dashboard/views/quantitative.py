"""Quantitative analysis view."""
from __future__ import annotations

import plotly.express as px
import streamlit as st

from dashboard.data_loader import load_events


def render(Session, filters: dict) -> None:
    st.subheader("Quantitative Analysis")

    df = load_events(Session, filters)
    if df.empty:
        st.info("No events match the current filters.")
        return

    # Summary statistics table for magnitude and depth.
    summary = df[["magnitude", "depth_km"]].describe().T
    summary = summary.rename(
        columns={"count": "count", "mean": "mean", "std": "std", "min": "min", "max": "max"}
    )
    st.markdown("**Summary statistics**")
    st.dataframe(summary, use_container_width=True)

    col1, col2 = st.columns(2)
    with col1:
        fig_mag = px.histogram(df, x="magnitude", nbins=40, title="Magnitude distribution",
                               color_discrete_sequence=["#4C78A8"])
        st.plotly_chart(fig_mag, use_container_width=True)
    with col2:
        fig_depth = px.histogram(df, x="depth_km", nbins=40, title="Depth distribution (km)",
                                 color_discrete_sequence=["#72B7B2"])
        st.plotly_chart(fig_depth, use_container_width=True)

    # Box plot of magnitude grouped by mag_type.
    box_df = df.dropna(subset=["magnitude"])
    if not box_df.empty:
        fig_box = px.box(
            box_df,
            x="mag_type",
            y="magnitude",
            title="Magnitude by magnitude type",
            color="mag_type",
        )
        st.plotly_chart(fig_box, use_container_width=True)

    # Scatter: depth vs magnitude, colored by alert.
    scatter_df = df.dropna(subset=["magnitude", "depth_km"]).copy()
    if not scatter_df.empty:
        scatter_df["alert"] = scatter_df["alert"].fillna("none")
        fig_scatter = px.scatter(
            scatter_df,
            x="depth_km",
            y="magnitude",
            color="alert",
            hover_data=["place", "time"],
            title="Depth vs magnitude (colored by alert)",
            color_discrete_map={
                "none": "#BBBBBB",
                "green": "#2CA02C",
                "yellow": "#E8C547",
                "orange": "#FF7F0E",
                "red": "#D62728",
            },
        )
        st.plotly_chart(fig_scatter, use_container_width=True)
