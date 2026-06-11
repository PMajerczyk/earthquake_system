"""Database layer — SQLAlchemy ORM only, no raw SQL strings.

Provides the engine/sessionmaker factories plus the insert/upsert and run-logging
helpers used by the collector and backfill scripts.
"""
from __future__ import annotations

from typing import Any, Iterable

from sqlalchemy import Engine, create_engine, event, select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session, sessionmaker

from .models import Base, CollectionRun, Event


def get_engine(db_path: str, *, echo: bool = False) -> Engine:
    """Create an Engine for the given SQLite path with WAL enabled on connect."""
    engine = create_engine(f"sqlite:///{db_path}", echo=echo, future=True)

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def get_sessionmaker(engine: Engine) -> sessionmaker[Session]:
    """Return a configured sessionmaker bound to ``engine``."""
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


def init_db(engine: Engine) -> None:
    """Create all tables from the ORM metadata."""
    Base.metadata.create_all(engine)


def upsert_events(session: Session, dicts: Iterable[dict[str, Any]]) -> tuple[int, int]:
    """Insert events, skipping duplicates by primary key (USGS event id).

    Returns ``(inserted, duplicate)``. Uses SQLite ``ON CONFLICT DO NOTHING``
    against the ``id`` primary key — still ORM-driven via the dialect insert
    construct (no hand-written SQL strings).
    """
    rows = list(dicts)
    if not rows:
        return (0, 0)

    # Determine which ids already exist so we can report duplicate counts.
    incoming_ids = {row["id"] for row in rows}
    existing_ids = set(
        session.scalars(
            select(Event.id).where(Event.id.in_(incoming_ids))
        ).all()
    )

    # De-duplicate within the incoming batch too (keep first occurrence).
    seen: set[str] = set()
    unique_rows: list[dict[str, Any]] = []
    for row in rows:
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        unique_rows.append(row)

    inserted_ids = {r["id"] for r in unique_rows} - existing_ids
    inserted = len(inserted_ids)
    duplicate = len(rows) - inserted

    stmt = sqlite_insert(Event).values(unique_rows).on_conflict_do_nothing(
        index_elements=["id"]
    )
    session.execute(stmt)
    session.commit()

    return (inserted, duplicate)


def log_collection_run(session: Session, **fields: Any) -> CollectionRun:
    """Create and commit a CollectionRun row; return the persisted object."""
    run = CollectionRun(**fields)
    session.add(run)
    session.commit()
    return run
