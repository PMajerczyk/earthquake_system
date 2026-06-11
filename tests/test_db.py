"""Tests for the ORM database layer using an in-memory SQLite engine."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, func, select

from collector.db import get_sessionmaker, log_collection_run, upsert_events
from collector.models import Base, CollectionRun, Event


@pytest.fixture()
def Session():
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return get_sessionmaker(engine)


def _event_dict(event_id: str, mag: float = 4.0) -> dict:
    return {
        "id": event_id,
        "time": datetime(2024, 1, 1, 12, 0, tzinfo=timezone.utc),
        "updated": None,
        "place": "Test place",
        "latitude": 10.0,
        "longitude": 20.0,
        "depth_km": 15.0,
        "magnitude": mag,
        "mag_type": "mb",
        "significance": 100,
        "alert": None,
        "tsunami": False,
        "felt": None,
        "nst": 10,
        "gap": 50.0,
        "rms": 0.5,
        "event_type": "earthquake",
        "source_api": "usgs",
    }


def test_upsert_inserts_new_rows(Session):
    with Session() as session:
        inserted, duplicate = upsert_events(
            session, [_event_dict("a"), _event_dict("b")]
        )
        assert inserted == 2
        assert duplicate == 0
        count = session.scalar(select(func.count(Event.id)))
        assert count == 2


def test_upsert_skips_duplicate_ids(Session):
    with Session() as session:
        upsert_events(session, [_event_dict("a")])
    with Session() as session:
        inserted, duplicate = upsert_events(
            session, [_event_dict("a"), _event_dict("c")]
        )
        assert inserted == 1
        assert duplicate == 1
        count = session.scalar(select(func.count(Event.id)))
        assert count == 2


def test_upsert_same_id_twice_no_duplicate_row(Session):
    with Session() as session:
        upsert_events(session, [_event_dict("a")])
        upsert_events(session, [_event_dict("a")])
        count = session.scalar(select(func.count(Event.id)))
        assert count == 1


def test_upsert_dedupes_within_batch(Session):
    with Session() as session:
        inserted, duplicate = upsert_events(
            session, [_event_dict("a"), _event_dict("a"), _event_dict("b")]
        )
        assert inserted == 2
        assert duplicate == 1
        count = session.scalar(select(func.count(Event.id)))
        assert count == 2


def test_upsert_empty_list(Session):
    with Session() as session:
        assert upsert_events(session, []) == (0, 0)


def test_log_collection_run_writes_row(Session):
    with Session() as session:
        run = log_collection_run(
            session,
            events_fetched=10,
            events_inserted=7,
            events_duplicate=3,
            window_start="2024-01-01T00:00:00",
            window_end="2024-01-01T02:00:00",
            notes="test run",
        )
        assert run.id is not None
        count = session.scalar(select(func.count(CollectionRun.id)))
        assert count == 1
        stored = session.scalar(select(CollectionRun))
        assert stored.events_fetched == 10
        assert stored.events_inserted == 7
        assert stored.notes == "test run"
