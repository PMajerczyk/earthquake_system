"""APScheduler-driven collection job.

Entry point: ``python -m collector.scheduler``

Runs ``collect_recent()`` once on startup, then every ``interval_minutes``.
Each run is logged to the ``collection_runs`` table.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.blocking import BlockingScheduler

from . import api_client
from .config import get_db_path, load_config
from .db import get_engine, get_sessionmaker, init_db, log_collection_run, upsert_events

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("collector.scheduler")


def _iso_utc(dt: datetime) -> str:
    """Format a datetime as an ISO 8601 string the FDSN API accepts (UTC)."""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def collect_recent(Session, config: dict) -> None:
    """Fetch the recent polling window from USGS and upsert into the DB."""
    coll = config["collection"]
    api = config["api"]

    now = datetime.now(timezone.utc)
    window_start = now - timedelta(minutes=coll["poll_window_minutes"])
    world = coll["region_presets"]["World"]

    params = {
        "starttime": _iso_utc(window_start),
        "endtime": _iso_utc(now),
        "minmagnitude": coll["min_magnitude"],
        "minlatitude": world["minlat"],
        "maxlatitude": world["maxlat"],
        "minlongitude": world["minlon"],
        "maxlongitude": world["maxlon"],
        "orderby": "time",
        "limit": api["max_limit"],
    }

    events = api_client.fetch_events(
        params,
        base_url=api["usgs_base"],
        timeout=api["timeout_seconds"],
        use_fallback=True,
        fallback_url=api.get("emsc_base", api_client.EMSC_BASE),
    )

    with Session() as session:
        if events is None:
            logger.warning("Fetch failed; logging an empty collection run")
            log_collection_run(
                session,
                events_fetched=0,
                events_inserted=0,
                events_duplicate=0,
                window_start=_iso_utc(window_start),
                window_end=_iso_utc(now),
                notes="fetch failed (USGS + fallback returned None)",
            )
            return

        inserted, duplicate = upsert_events(session, events)
        log_collection_run(
            session,
            events_fetched=len(events),
            events_inserted=inserted,
            events_duplicate=duplicate,
            window_start=_iso_utc(window_start),
            window_end=_iso_utc(now),
            notes="scheduled collect_recent",
        )

    logger.info(
        "collect_recent: fetched=%d inserted=%d duplicate=%d",
        len(events),
        inserted,
        duplicate,
    )


def main() -> None:
    config = load_config()
    engine = get_engine(get_db_path(config))
    init_db(engine)
    Session = get_sessionmaker(engine)

    # Run once immediately so the DB is fresh on startup.
    collect_recent(Session, config)

    interval = config["collection"]["interval_minutes"]
    scheduler = BlockingScheduler(timezone="UTC")
    scheduler.add_job(
        collect_recent,
        "interval",
        minutes=interval,
        args=[Session, config],
        id="collect_recent",
        max_instances=1,
        coalesce=True,
    )
    logger.info("Scheduler started; collecting every %d minutes (UTC). Ctrl-C to stop.", interval)
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler stopped.")


if __name__ == "__main__":
    main()
