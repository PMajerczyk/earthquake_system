"""Streamlit dashboard entry point.

Run with: ``streamlit run dashboard/app.py``
"""
from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

from collector.config import get_db_path, load_config
from collector.db import get_engine, get_sessionmaker
from dashboard.data_loader import get_depth_bounds, get_magnitude_bounds
from dashboard.views import quantitative, spatial, time_series

st.set_page_config(page_title="Global Earthquake Monitor", layout="wide")


@st.cache_resource
def _get_session_factory():
    config = load_config()
    engine = get_engine(get_db_path(config))
    return get_sessionmaker(engine)


def _build_sidebar(config: dict, Session) -> dict:
    st.sidebar.title("Filters")

    # 1. Date range — default last 14 days.
    today = datetime.now(timezone.utc).date()
    default_start = today - timedelta(days=14)
    date_range = st.sidebar.date_input(
        "Date range",
        value=(default_start, today),
    )
    if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
        start_date, end_date = date_range
    else:
        start_date, end_date = default_start, today
    start_time = datetime.combine(start_date, datetime.min.time(), tzinfo=timezone.utc)
    end_time = datetime.combine(end_date, datetime.max.time(), tzinfo=timezone.utc)

    # 2. Region preset or custom bounding box.
    presets = config["collection"]["region_presets"]
    region_name = st.sidebar.selectbox("Region preset", list(presets.keys()))
    use_custom = st.sidebar.checkbox("Custom bounding box")
    if use_custom:
        c1, c2 = st.sidebar.columns(2)
        minlat = c1.number_input("Min lat", -90.0, 90.0, -90.0)
        maxlat = c2.number_input("Max lat", -90.0, 90.0, 90.0)
        minlon = c1.number_input("Min lon", -180.0, 180.0, -180.0)
        maxlon = c2.number_input("Max lon", -180.0, 180.0, 180.0)
        bbox = {"minlat": minlat, "maxlat": maxlat, "minlon": minlon, "maxlon": maxlon}
    else:
        p = presets[region_name]
        bbox = {"minlat": p["minlat"], "maxlat": p["maxlat"], "minlon": p["minlon"], "maxlon": p["maxlon"]}

    # 3. Magnitude range slider.
    mag_lo, mag_hi = get_magnitude_bounds(Session)
    magnitude_range = st.sidebar.slider(
        "Magnitude range", min_value=float(mag_lo), max_value=float(mag_hi),
        value=(float(mag_lo), float(mag_hi)), step=0.1,
    )

    # 4. Depth range slider.
    depth_lo, depth_hi = get_depth_bounds(Session)
    depth_range = st.sidebar.slider(
        "Depth range (km)", min_value=float(depth_lo), max_value=float(depth_hi),
        value=(float(depth_lo), float(depth_hi)), step=1.0,
    )

    # 5. Aggregation level.
    aggregation = st.sidebar.selectbox(
        "Aggregation level", ["raw", "hourly", "daily", "weekly", "monthly"], index=2
    )

    # 6. Alert levels + min significance.
    alerts = st.sidebar.multiselect(
        "Alert level", ["none", "green", "yellow", "orange", "red"], default=[]
    )
    min_significance = st.sidebar.slider("Min significance", 0, 2000, 0, step=10)

    return {
        "start_time": start_time,
        "end_time": end_time,
        "region_name": region_name,
        "bbox": bbox,
        "magnitude_range": magnitude_range,
        "depth_range": depth_range,
        "aggregation": aggregation,
        "alerts": alerts,
        "min_significance": min_significance,
    }


def main() -> None:
    config = load_config()
    Session = _get_session_factory()

    st.title("🌍 Global Earthquake Monitor")
    st.caption("Live seismic data collected from the USGS Earthquake API.")

    filters = _build_sidebar(config, Session)

    tab_ts, tab_quant, tab_spatial = st.tabs(
        ["📈 Time Series", "📊 Quantitative", "🗺️ Spatial"]
    )
    with tab_ts:
        time_series.render(Session, filters)
    with tab_quant:
        quantitative.render(Session, filters)
    with tab_spatial:
        spatial.render(Session, filters)


# Streamlit runs this module top-to-bottom on every rerun.
main()
