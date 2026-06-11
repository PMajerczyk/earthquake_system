"""Spatial analysis view — Folium map + heatmap."""
from __future__ import annotations

import folium
import streamlit as st
from folium.plugins import HeatMap
from streamlit_folium import st_folium

from dashboard.data_loader import load_events

ALERT_COLORS = {
    "green": "#2CA02C",
    "yellow": "#E8C547",
    "orange": "#FF7F0E",
    "red": "#D62728",
}


def _depth_color(depth_km) -> str:
    """Shallow = warm, deep = cool."""
    if depth_km is None:
        return "#888888"
    if depth_km < 30:
        return "#D62728"
    if depth_km < 70:
        return "#FF7F0E"
    if depth_km < 300:
        return "#1F77B4"
    return "#2C3E81"


def render(Session, filters: dict) -> None:
    st.subheader("Spatial Distribution")

    df = load_events(Session, filters)
    if df.empty:
        st.info("No events match the current filters.")
        return

    color_by = st.radio("Color markers by", ["depth", "alert"], horizontal=True)

    bbox = filters.get("bbox")
    if bbox:
        center = [(bbox["minlat"] + bbox["maxlat"]) / 2, (bbox["minlon"] + bbox["maxlon"]) / 2]
    else:
        center = [df["latitude"].mean(), df["longitude"].mean()]

    fmap = folium.Map(location=center, zoom_start=3, tiles="CartoDB positron")

    heat_points = []
    for _, row in df.iterrows():
        mag = row["magnitude"] if row["magnitude"] is not None else 0.0
        radius = max(3, mag * 2.5)
        if color_by == "alert":
            color = ALERT_COLORS.get(row["alert"], "#888888")
        else:
            color = _depth_color(row["depth_km"])

        popup = folium.Popup(
            html=(
                f"<b>{row['place'] or 'Unknown'}</b><br>"
                f"Magnitude: {row['magnitude']}<br>"
                f"Depth: {row['depth_km']} km<br>"
                f"Time (UTC): {row['time']}<br>"
                f"Alert: {row['alert'] or 'none'}"
            ),
            max_width=300,
        )
        folium.CircleMarker(
            location=[row["latitude"], row["longitude"]],
            radius=radius,
            color=color,
            fill=True,
            fill_color=color,
            fill_opacity=0.6,
            popup=popup,
        ).add_to(fmap)

        heat_points.append([row["latitude"], row["longitude"], max(mag, 0.1)])

    HeatMap(heat_points, radius=12, blur=15, name="Magnitude heatmap").add_to(fmap)
    folium.LayerControl().add_to(fmap)

    st_folium(fmap, use_container_width=True, height=560, returned_objects=[])
