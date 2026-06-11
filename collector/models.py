from __future__ import annotations
from datetime import datetime
from sqlalchemy import String, Integer, Float, Boolean, DateTime, Index, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Event(Base):
    __tablename__ = "events"

    # USGS event id (e.g. "us7000abcd") is globally unique → natural primary key.
    id: Mapped[str] = mapped_column(String, primary_key=True)
    time: Mapped[datetime] = mapped_column(DateTime, index=True)   # UTC, from epoch ms
    updated: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    place: Mapped[str | None] = mapped_column(String)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    depth_km: Mapped[float | None] = mapped_column(Float)
    magnitude: Mapped[float | None] = mapped_column(Float, index=True)
    mag_type: Mapped[str | None] = mapped_column(String)
    significance: Mapped[int | None] = mapped_column(Integer)      # "sig"
    alert: Mapped[str | None] = mapped_column(String)              # green/yellow/orange/red
    tsunami: Mapped[bool] = mapped_column(Boolean, default=False)
    felt: Mapped[int | None] = mapped_column(Integer)
    nst: Mapped[int | None] = mapped_column(Integer)               # number of stations
    gap: Mapped[float | None] = mapped_column(Float)
    rms: Mapped[float | None] = mapped_column(Float)
    event_type: Mapped[str | None] = mapped_column(String)         # "earthquake", "quarry", ...
    source_api: Mapped[str] = mapped_column(String, default="usgs")

    __table_args__ = (
        Index("idx_events_time_mag", "time", "magnitude"),
    )


class CollectionRun(Base):
    __tablename__ = "collection_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    events_fetched: Mapped[int] = mapped_column(Integer, default=0)
    events_inserted: Mapped[int] = mapped_column(Integer, default=0)
    events_duplicate: Mapped[int] = mapped_column(Integer, default=0)
    window_start: Mapped[str | None] = mapped_column(String)
    window_end: Mapped[str | None] = mapped_column(String)
    notes: Mapped[str | None] = mapped_column(String)
