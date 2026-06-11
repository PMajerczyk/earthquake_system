# 04 — Kluczowe miejsca w kodzie

Mapa „gdzie czego szukać”. Przy obronie wystarczy otworzyć te pliki i wskazać fragmenty.

## Zbieranie danych

### [collector/models.py](../collector/models.py) — schemat (źródło prawdy)
- `class Base(DeclarativeBase)` — baza modeli SQLAlchemy 2.0.
- `class Event` — tabela `events`; **id jako klucz główny** (string z USGS).
- `class CollectionRun` — dziennik przebiegów zbierania.
- `__table_args__` z `Index("idx_events_time_mag", "time", "magnitude")` — indeks złożony.

### [collector/api_client.py](../collector/api_client.py) — klient USGS
- `fetch_events(params)` — pobiera GeoJSON, zwraca listę znormalizowanych dictów albo
  `None` przy błędzie (HTTP/JSON). Opcjonalny fallback na EMSC.
- `normalize_feature(feature)` — mapuje jeden obiekt GeoJSON na dict pasujący 1:1 do `Event`.
- `_ms_to_utc(ms)` — epoch ms → `datetime` w UTC (z zabezpieczeniem przed błędami).
- `_to_int` / `_to_float` — bezpieczne konwersje brakujących/null pól.

### [collector/db.py](../collector/db.py) — warstwa bazy (ORM)
- `get_engine(db_path)` — tworzy engine + listener włączający **WAL** i klucze obce.
- `get_sessionmaker(engine)` — fabryka sesji.
- `init_db(engine)` — `Base.metadata.create_all` (tworzy tabele).
- `upsert_events(session, dicts)` — wstawianie z deduplikacją, zwraca `(inserted, duplicate)`.
- `log_collection_run(session, **fields)` — zapis wiersza do `collection_runs`.

### [collector/scheduler.py](../collector/scheduler.py) — harmonogram
- `collect_recent(Session, config)` — liczy okno czasu, woła `fetch_events`,
  robi `upsert_events`, loguje przebieg.
- `main()` — uruchamia raz na starcie, potem `BlockingScheduler` co `interval_minutes` (UTC).

### [collector/config.py](../collector/config.py) — konfiguracja
- `load_config()` — czyta `config.yaml` (z cache).
- `get_db_path()` — ścieżka bazy z configu lub ze zmiennej `EARTHQUAKE_DB_PATH`.

## Skrypty

### [scripts/init_db.py](../scripts/init_db.py)
Tworzy tabele z modeli. Uruchamiane jako pierwsze.

### [scripts/backfill.py](../scripts/backfill.py)
- `backfill(days, min_mag)` — pętla **dzień po dniu** (limit 20000/zapytanie),
  upsert wszystkiego, jeden zbiorczy wpis do `collection_runs` z `notes="backfill ..."`.

## Dashboard

### [dashboard/app.py](../dashboard/app.py) — punkt wejścia
- `_build_sidebar()` — wszystkie filtry globalne (data, region, magnituda, głębokość,
  agregacja, alert + istotność) → zwraca dict `filters`.
- `main()` — 3 zakładki `st.tabs`, każda woła `render(Session, filters)`.
- `_get_session_factory()` — cache’owana fabryka sesji (`@st.cache_resource`).

### [dashboard/data_loader.py](../dashboard/data_loader.py) — odczyt (tylko ORM)
- `_apply_filters(stmt, filters)` — dokleja `.where(...)` z filtrów.
- `load_events()` — `select(Event)` → pandas DataFrame.
- `load_aggregated()` — kubełkowanie czasu przez `func.strftime` + `func.count/avg/min/max`.
- `get_magnitude_bounds` / `get_depth_bounds` / `get_time_bounds` — `func.min/max` do suwaków.
- `PARAM_COLUMNS` — mapa etykiet UI na **atrybuty modelu** (nie nazwy kolumn).

### [dashboard/views/time_series.py](../dashboard/views/time_series.py)
Słupki liczby zdarzeń + linia średniej magnitudy (oś podwójna) oraz krzywa skumulowana
(liczba + energia z wzoru Gutenberga-Richtera). Rozwijana tabela danych.

### [dashboard/views/quantitative.py](../dashboard/views/quantitative.py)
Tabela statystyk, histogramy magnitudy i głębokości, box plot wg `mag_type`,
scatter głębokość–magnituda kolorowany alertem.

### [dashboard/views/spatial.py](../dashboard/views/spatial.py)
Mapa Folium: `CircleMarker` na zdarzenie (promień ~ magnituda, kolor wg głębokości lub
alertu), `HeatMap` ważony magnitudą, popup z opisem.

## Testy

- [tests/test_api_client.py](../tests/test_api_client.py) — mock `requests`, normalizacja, obsługa błędów, fallback.
- [tests/test_db.py](../tests/test_db.py) — baza w pamięci, upsert, deduplikacja, logowanie przebiegu.

## Konfiguracja

- [config.yaml](../config.yaml) — interwał, min. magnituda, okno odpytywania, presety regionów,
  endpointy API, ścieżka bazy.
