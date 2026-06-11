"""One-time historical backfill of earthquake events.

Usage: ``python scripts/backfill.py [--days N] [--min-mag M]``

USGS caps results at 20000 per request, so for wide windows we page day-by-day,
sleeping briefly between requests, and upsert everything. A single CollectionRun
summary row is logged with ``notes="backfill ..."``.
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from collector import api_client
from collector.config import get_db_path, load_config
from collector.db import get_engine, get_sessionmaker, init_db, log_collection_run, upsert_events


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def backfill(days: int, min_mag: float, *, sleep_seconds: float = 0.5) -> None:
    config = load_config()
    api = config["api"]
    world = config["collection"]["region_presets"]["World"]

    engine = get_engine(get_db_path(config))
    init_db(engine)
    Session = get_sessionmaker(engine)

    now = datetime.now(timezone.utc)
    start = now - timedelta(days=days)

    total_fetched = 0
    total_inserted = 0
    total_duplicate = 0

    # Page day-by-day to stay under the 20000-result cap.
    day_start = start
    with Session() as session:
        while day_start < now:
            day_end = min(day_start + timedelta(days=1), now)
            params = {
                "starttime": _iso_utc(day_start),
                "endtime": _iso_utc(day_end),
                "minmagnitude": min_mag,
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
            if events:
                inserted, duplicate = upsert_events(session, events)
                total_fetched += len(events)
                total_inserted += inserted
                total_duplicate += duplicate
                print(
                    f"{_iso_utc(day_start)} → {_iso_utc(day_end)}: "
                    f"fetched={len(events)} inserted={inserted} duplicate={duplicate}"
                )
            else:
                print(f"{_iso_utc(day_start)} → {_iso_utc(day_end)}: no events / fetch failed")

            day_start = day_end
            time.sleep(sleep_seconds)

        log_collection_run(
            session,
            events_fetched=total_fetched,
            events_inserted=total_inserted,
            events_duplicate=total_duplicate,
            window_start=_iso_utc(start),
            window_end=_iso_utc(now),
            notes=f"backfill --days {days} --min-mag {min_mag}",
        )

    print(
        f"\nBackfill complete: fetched={total_fetched} "
        f"inserted={total_inserted} duplicate={total_duplicate}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill historical earthquake events.")
    parser.add_argument("--days", type=int, default=30, help="Number of past days to load.")
    parser.add_argument("--min-mag", type=float, default=2.5, help="Minimum magnitude.")
    args = parser.parse_args()
    backfill(days=args.days, min_mag=args.min_mag)


if __name__ == "__main__":
    main()
