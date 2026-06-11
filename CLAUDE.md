# CLAUDE.md — Data Logging & Visualization System (Global Earthquake Monitor)

## Project Overview

Build an earthquake data collection and visualization system:
- Python script collects seismic events from the **USGS Earthquake API** every 15–30 minutes
- Data stored in **SQLite**, accessed **only through the SQLAlchemy ORM** (no raw SQL strings)
- Interactive **Streamlit** dashboard with **Plotly** charts and **Folium** maps
- Covers all three analysis categories: time series, quantitative, spatial

**Team:** Paweł Majerczyk, Jakub Gicala

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.10+ |
| Scheduler | APScheduler |
| Database | SQLite |
| **ORM** | **SQLAlchemy 2.0 (declarative models, `Mapped` / `mapped_column`)** |
| HTTP client | requests |
| Dashboard | Streamlit |
| Charts | Plotly |
| Maps | Folium + streamlit-folium |
| Config | PyYAML (+ python-dotenv, optional) |
| Testing | pytest |

> **Key design rule:** Every database read and write goes through SQLAlchemy ORM
> sessions and model objects. There must be **no hand-written SQL strings** anywhere
> in the codebase (the dashboard included). Use `select()`, `func`, and ORM relationships.

---

## Project Structure

```
earthquake_system/
├── CLAUDE.md
├── .env                    # optional; USGS needs NO key. Only for overrides.
├── .gitignore
├── requirements.txt
├── config.yaml             # collection settings, region presets, thresholds
├── data/
│   └── earthquakes.db      # SQLite database (auto-created)
├── collector/
│   ├── __init__.py
│   ├── api_client.py       # USGS FDSN client + GeoJSON → dict normalizer
│   ├── models.py           # SQLAlchemy declarative models (Base, Event, CollectionRun)
│   ├── db.py               # engine, session factory, ORM insert/upsert helpers
│   └── scheduler.py        # APScheduler job setup
├── dashboard/
│   ├── __init__.py
│   ├── app.py              # Streamlit entry point + sidebar filters
│   ├── data_loader.py      # ORM queries returning pandas DataFrames
│   └── views/
│       ├── __init__.py
│       ├── time_series.py
│       ├── quantitative.py
│       └── spatial.py
├── scripts/
│   ├── __init__.py
│   ├── init_db.py          # create tables via Base.metadata.create_all
│   └── backfill.py         # one-time historical load (past N days)
└── tests/
    ├── __init__.py
    ├── test_api_client.py
    └── test_db.py
```

---

## Step 1: Environment Setup

`requirements.txt`:
```
requests
apscheduler
sqlalchemy>=2.0
python-dotenv
pyyaml
streamlit
plotly
folium
streamlit-folium
pandas
pytest
```

`.gitignore`:
```
.env
data/
__pycache__/
*.pyc
.pytest_cache/
*.db
*.db-wal
*.db-shm
```

> The USGS API requires **no API key**, so `.env` is optional. Keep it only for
> optional overrides (e.g. a custom DB path). Never hardcode the DB path — read it
> from `config.yaml`.

---

## Step 2: config.yaml

```yaml
collection:
  interval_minutes: 20
  min_magnitude: 2.5          # ignore very small events to keep volume sane
  poll_window_minutes: 120    # re-query last 2h each run; duplicates are skipped by event id
  # Default global bounding box (whole world). Region presets are for the dashboard.
  region_presets:
    World:        {minlat: -90,  maxlat: 90,   minlon: -180, maxlon: 180}
    Europe:       {minlat: 34,   maxlat: 72,   minlon: -25,  maxlon: 45}
    Mediterranean:{minlat: 30,   maxlat: 47,   minlon: -10,  maxlon: 40}
    Japan:        {minlat: 24,   maxlat: 46,   minlon: 122,  maxlon: 150}
    California:   {minlat: 32,   maxlat: 42,   minlon: -125, maxlon: -114}

api:
  usgs_base: https://earthquake.usgs.gov/fdsnws/event/1/query
  timeout_seconds: 30
  max_limit: 20000            # USGS hard cap per request

database:
  path: data/earthquakes.db
```

---

## Step 3: ORM Models (collector/models.py)

Use **SQLAlchemy 2.0 declarative style**. This file is the single source of truth
for the schema — `init_db.py` calls `Base.metadata.create_all(engine)`; there is no
separate `SCHEMA_SQL`.

```python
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
```

Notes:
- Store `time`/`updated` as real `datetime` (UTC). The USGS API returns **epoch
  milliseconds**, so convert with `datetime.fromtimestamp(ms / 1000, tz=timezone.utc)`.
- Using the USGS event id as the primary key makes duplicate handling trivial.

---

## Step 4: API Client (collector/api_client.py)

### `fetch_events(params) -> list[dict] | None`
- GET `https://earthquake.usgs.gov/fdsnws/event/1/query`
- Always pass `format=geojson`.
- Supported query params we use: `starttime`, `endtime` (ISO 8601 UTC),
  `minmagnitude`, `minlatitude`, `maxlatitude`, `minlongitude`, `maxlongitude`,
  `orderby=time`, `limit`.
- Parse the GeoJSON `features` array; return a list of **normalized dicts** (see below).
- Return `None` on any HTTP/JSON error (log a warning, never crash).

### GeoJSON → normalized dict
Each feature looks like:
```json
{
  "id": "us7000abcd",
  "properties": {
    "mag": 4.8, "place": "120 km S of ...", "time": 1700000000000,
    "updated": 1700000100000, "tz": null, "felt": 12, "alert": "green",
    "tsunami": 0, "sig": 354, "magType": "mb", "type": "earthquake",
    "nst": 45, "gap": 78.0, "rms": 0.9
  },
  "geometry": { "type": "Point", "coordinates": [longitude, latitude, depth_km] }
}
```

Normalized dict (keys map 1:1 onto `Event` columns):
```python
{
    "id": "us7000abcd",
    "time": datetime(...UTC...),
    "updated": datetime(...UTC...) or None,
    "place": "120 km S of ...",
    "latitude": -23.5,
    "longitude": -70.1,
    "depth_km": 35.0,
    "magnitude": 4.8,
    "mag_type": "mb",
    "significance": 354,
    "alert": "green",        # may be None
    "tsunami": False,
    "felt": 12,              # may be None
    "nst": 45,
    "gap": 78.0,
    "rms": 0.9,
    "event_type": "earthquake",
    "source_api": "usgs",
}
```

Helper: `_ms_to_utc(ms) -> datetime | None`. Guard every `properties.get(...)` and
`geometry["coordinates"]` access — fields are frequently missing or null.

### Backup source (fallback)
If USGS returns an error, optionally retry against the EMSC FDSN endpoint
`https://www.seismicportal.eu/fdsnws/event/1/query` (same FDSN parameters, same
GeoJSON shape). Set `source_api="emsc"` for those rows. This is a nice-to-have;
implement only if time permits.

---

## Step 5: DB Layer (collector/db.py)

All access via SQLAlchemy. No raw SQL.

Implement:
- `get_engine(db_path) -> Engine` — `create_engine(f"sqlite:///{db_path}")`; enable
  WAL via an event listener on connect (`PRAGMA journal_mode=WAL; PRAGMA foreign_keys=ON;`).
- `get_sessionmaker(engine) -> sessionmaker` — returns a configured `sessionmaker`.
- `upsert_events(session, dicts) -> tuple[int, int]` — returns `(inserted, duplicate)`.
  Use `session.get(Event, d["id"])` to detect existing rows, or SQLite
  `insert(...).on_conflict_do_nothing(index_elements=["id"])` from
  `sqlalchemy.dialects.sqlite`. Skip duplicates by primary key (event id).
- `log_collection_run(session, **fields)` — create a `CollectionRun` row and commit.

Always use sessions as context managers (`with Session() as s: ... s.commit()`).

---

## Step 6: Scheduler (collector/scheduler.py)

```
# Entry point: python -m collector.scheduler
# APScheduler BlockingScheduler, timezone=UTC
# On startup: run collect_recent() once, then schedule every interval_minutes
# Each run logged to collection_runs table
```

`collect_recent()` logic:
1. Load `config.yaml`.
2. Compute `starttime = now - poll_window_minutes`, `endtime = now` (UTC ISO).
3. Call `fetch_events` with global bounding box + `minmagnitude` from config.
4. Normalize → `upsert_events` through an ORM session.
5. Write a `CollectionRun` summary; print counts to stdout.

---

## Step 7: Historical Backfill (scripts/backfill.py)

```
python scripts/backfill.py [--days N] [--min-mag M]
```
- USGS allows large date ranges but caps results at 20000 per request. For a wide
  window, **page by day** (loop day-by-day, `starttime`/`endtime` 24h apart) to stay
  under the cap, sleeping briefly between requests.
- Upsert all events; log one `CollectionRun` with `notes="backfill ..."`.
- Default `--days 30`, `--min-mag 2.5`.

> Run this **first**, right after `init_db.py`, so the dashboard has data immediately
> instead of waiting two weeks.

---

## Step 8: Streamlit Dashboard

### dashboard/app.py
- `st.set_page_config(layout="wide")`, title, then 3 tabs via `st.tabs`.
- Sidebar **global filters** (apply to all tabs):
  1. **Date range** (default: last 14 days)
  2. **Region preset** (from `config.yaml`) or custom bounding box
  3. **Magnitude range** slider (min–max)
  4. **Depth range** slider (min–max)
  5. **Aggregation level** (raw / hourly / daily / weekly / monthly)
  6. **Alert level** multiselect (none/green/yellow/orange/red) + min **significance** slider
- Build a `filters` dict and pass it to each view's `render(sessionmaker, filters)`.

### dashboard/data_loader.py  (ORM ONLY)
- Holds the `sessionmaker` (read-only usage).
- `load_events(Session, filters) -> pd.DataFrame` — build a SQLAlchemy `select(Event)`
  with `.where(...)` clauses assembled from the filters, then
  `pd.DataFrame([row.__dict__ ...])` or `pd.read_sql(stmt, conn)` using the ORM
  statement (`session.execute(stmt)`), **not** a raw SQL string.
- `load_aggregated(Session, filters)` — use SQLAlchemy `func.strftime` /
  `func.date_trunc`-style bucketing (on SQLite use `func.strftime(fmt, Event.time)`)
  with `func.count`, `func.avg(Event.magnitude)` grouped by the time bucket.
- `get_magnitude_bounds(Session)`, `get_depth_bounds(Session)` — `func.min`/`func.max`.
- `PARAM_COLUMNS = {"magnitude": Event.magnitude, "depth": Event.depth_km, ...}` —
  map UI labels to **model attributes**, not column-name strings.

### views/time_series.py
- Plotly: events-per-bucket bar chart + average-magnitude line (dual view), and a
  cumulative-count or cumulative-energy curve. x = time bucket.
- Collapsible data table below.

### views/quantitative.py
- Summary table: count, min/max/mean/std of magnitude and depth.
- Histogram of magnitude; histogram of depth.
- Box plot of magnitude grouped by region preset or by `mag_type`.
- Scatter: depth (x) vs magnitude (y), coloured by alert.

### views/spatial.py
- Folium map centered on the selected region.
- One `CircleMarker` per event, radius scaled by magnitude, colour by depth or alert.
- `folium.plugins.HeatMap` weighted by magnitude.
- Popup: place, magnitude, depth, time (UTC), alert. Render with `folium_static` or
  `st_folium`.

---

## Step 9: Running the System

```bash
pip install -r requirements.txt
python scripts/init_db.py            # create tables via ORM metadata
python scripts/backfill.py --days 30 # load history so the dashboard isn't empty
python -m collector.scheduler        # Terminal 1 — keep running for live updates
streamlit run dashboard/app.py       # Terminal 2 — dashboard
```

---

## Step 10: Tests (pytest)

`tests/test_api_client.py`:
- Mock `requests.get` with a sample GeoJSON `FeatureCollection`.
- Assert the normalizer maps fields correctly (epoch ms → UTC datetime,
  coordinates → lat/lon/depth, missing fields → None, `tsunami` 0/1 → bool).
- Assert `fetch_events` returns `None` on HTTP error / network error / bad JSON.

`tests/test_db.py`:
- Use an **in-memory SQLite engine** (`create_engine("sqlite:///:memory:")`) and
  `Base.metadata.create_all(engine)`.
- Test `upsert_events` inserts new rows and returns the right `(inserted, duplicate)`.
- Test that upserting the same event id twice does **not** create a duplicate.
- Test `log_collection_run` writes a `CollectionRun` row.

Run: `pytest tests/ -v`

---

## Important Rules

1. **ORM only — no raw SQL strings.** Every read/write uses SQLAlchemy models,
   `select()`, and `func`. This is the core requirement that distinguishes this project.
2. **Always use UTC.** USGS returns epoch milliseconds; convert to timezone-aware UTC
   `datetime` on ingest. Display can localize, storage stays UTC.
3. **Handle duplicates gracefully.** The USGS event id is the primary key; upsert with
   conflict-do-nothing / existence check.
4. **Never crash on a bad response.** API client returns `None`/`[]` and logs a warning.
5. **DB path from config**, never hardcoded.
6. **WAL mode on SQLite** so the collector can write while the dashboard reads.
7. **Sessions are short-lived** and always closed (context managers).

---

## Start Order

1. `pip install -r requirements.txt`
2. `python scripts/init_db.py` — creates tables from the ORM models
3. `python scripts/backfill.py --days 30` — populates history immediately
4. `python -m collector.scheduler` — keep running for live data
5. `streamlit run dashboard/app.py` — open the dashboard
