"""Read-only data access for the dashboard — SQLAlchemy ORM only, no raw SQL.

All queries are assembled from ``select(Event)`` / ``func`` constructs and return
pandas DataFrames for the views to plot.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from collector.models import Event

# Map UI labels to model attributes (not column-name strings), per the spec.
PARAM_COLUMNS = {
    "magnitude": Event.magnitude,
    "depth": Event.depth_km,
    "significance": Event.significance,
    "felt": Event.felt,
    "gap": Event.gap,
    "rms": Event.rms,
}

# strftime format strings for SQLite time bucketing per aggregation level.
AGG_FORMATS = {
    "hourly": "%Y-%m-%d %H:00",
    "daily": "%Y-%m-%d",
    "weekly": "%Y-%W",
    "monthly": "%Y-%m",
}


def _apply_filters(stmt, filters: dict[str, Any]):
    """Attach ``.where(...)`` clauses to a select statement from the filters dict."""
    start: datetime | None = filters.get("start_time")
    end: datetime | None = filters.get("end_time")
    if start is not None:
        stmt = stmt.where(Event.time >= start)
    if end is not None:
        stmt = stmt.where(Event.time <= end)

    bbox = filters.get("bbox")
    if bbox:
        stmt = stmt.where(
            Event.latitude >= bbox["minlat"],
            Event.latitude <= bbox["maxlat"],
            Event.longitude >= bbox["minlon"],
            Event.longitude <= bbox["maxlon"],
        )

    mag_range = filters.get("magnitude_range")
    if mag_range:
        lo, hi = mag_range
        stmt = stmt.where(Event.magnitude >= lo, Event.magnitude <= hi)

    depth_range = filters.get("depth_range")
    if depth_range:
        lo, hi = depth_range
        stmt = stmt.where(Event.depth_km >= lo, Event.depth_km <= hi)

    alerts = filters.get("alerts")
    if alerts:
        # "none" maps to a NULL alert; explicit named levels match directly.
        conditions = []
        named = [a for a in alerts if a != "none"]
        if named:
            conditions.append(Event.alert.in_(named))
        if "none" in alerts:
            conditions.append(Event.alert.is_(None))
        if conditions:
            from sqlalchemy import or_

            stmt = stmt.where(or_(*conditions))

    min_sig = filters.get("min_significance")
    if min_sig:
        stmt = stmt.where(Event.significance >= min_sig)

    return stmt


def load_events(Session: sessionmaker[Session], filters: dict[str, Any]) -> pd.DataFrame:
    """Return filtered events as a DataFrame, ordered by time."""
    stmt = select(Event).order_by(Event.time)
    stmt = _apply_filters(stmt, filters)

    with Session() as session:
        events = session.scalars(stmt).all()

    records = []
    for e in events:
        records.append(
            {
                "id": e.id,
                "time": e.time,
                "updated": e.updated,
                "place": e.place,
                "latitude": e.latitude,
                "longitude": e.longitude,
                "depth_km": e.depth_km,
                "magnitude": e.magnitude,
                "mag_type": e.mag_type,
                "significance": e.significance,
                "alert": e.alert,
                "tsunami": e.tsunami,
                "felt": e.felt,
                "nst": e.nst,
                "gap": e.gap,
                "rms": e.rms,
                "event_type": e.event_type,
                "source_api": e.source_api,
            }
        )

    df = pd.DataFrame.from_records(records)
    if not df.empty:
        df["time"] = pd.to_datetime(df["time"], utc=True)
    return df


def load_aggregated(
    Session: sessionmaker[Session], filters: dict[str, Any]
) -> pd.DataFrame:
    """Return time-bucketed aggregates (count, avg/min/max magnitude).

    Uses ``func.strftime`` for SQLite bucketing; raw level falls back to per-event.
    """
    level = filters.get("aggregation", "daily")
    if level == "raw" or level not in AGG_FORMATS:
        df = load_events(Session, filters)
        if df.empty:
            return pd.DataFrame(columns=["bucket", "count", "avg_magnitude", "max_magnitude", "min_magnitude"])
        return pd.DataFrame(
            {
                "bucket": df["time"],
                "count": 1,
                "avg_magnitude": df["magnitude"],
                "max_magnitude": df["magnitude"],
                "min_magnitude": df["magnitude"],
            }
        )

    fmt = AGG_FORMATS[level]
    bucket = func.strftime(fmt, Event.time).label("bucket")
    stmt = select(
        bucket,
        func.count(Event.id).label("count"),
        func.avg(Event.magnitude).label("avg_magnitude"),
        func.max(Event.magnitude).label("max_magnitude"),
        func.min(Event.magnitude).label("min_magnitude"),
    )
    stmt = _apply_filters(stmt, filters).group_by(bucket).order_by(bucket)

    with Session() as session:
        rows = session.execute(stmt).all()

    return pd.DataFrame(
        rows,
        columns=["bucket", "count", "avg_magnitude", "max_magnitude", "min_magnitude"],
    )


def get_magnitude_bounds(Session: sessionmaker[Session]) -> tuple[float, float]:
    """Return (min, max) magnitude across all events, with sane fallbacks."""
    with Session() as session:
        lo, hi = session.execute(
            select(func.min(Event.magnitude), func.max(Event.magnitude))
        ).one()
    if lo is None or hi is None:
        return (0.0, 10.0)
    return (float(lo), float(hi))


def get_depth_bounds(Session: sessionmaker[Session]) -> tuple[float, float]:
    """Return (min, max) depth_km across all events, with sane fallbacks."""
    with Session() as session:
        lo, hi = session.execute(
            select(func.min(Event.depth_km), func.max(Event.depth_km))
        ).one()
    if lo is None or hi is None:
        return (0.0, 700.0)
    return (float(lo), float(hi))


def get_time_bounds(Session: sessionmaker[Session]) -> tuple[datetime | None, datetime | None]:
    """Return (min, max) event time across all events."""
    with Session() as session:
        lo, hi = session.execute(
            select(func.min(Event.time), func.max(Event.time))
        ).one()
    return (lo, hi)
