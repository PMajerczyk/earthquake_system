# 02 — Baza danych od zera

Ten dokument tłumaczy bazę „od zera”: czym jest, jak powstaje, jak wygląda schemat
i jak ją podejrzeć.

## Czym jest baza w tym projekcie

- **Silnik:** SQLite — baza w **jednym pliku** (`data/earthquakes.db`), bez serwera.
- **Dostęp:** wyłącznie przez **SQLAlchemy ORM**. Nie piszemy SQL-a ręcznie.
- **Tryb WAL** (Write-Ahead Logging) — pozwala pisać (zbieracz) i czytać (dashboard)
  jednocześnie bez blokad.

Ścieżka bazy **nie jest zahardkodowana** — pochodzi z `config.yaml`
(`database.path`), z możliwością nadpisania zmienną `EARTHQUAKE_DB_PATH`.

## Jak baza powstaje

Schemat jest definiowany **tylko raz** — w modelach ORM ([collector/models.py](../collector/models.py)).
Nie ma osobnego pliku `schema.sql`. Tabele tworzy:

```bash
python scripts/init_db.py
```

co pod spodem wywołuje:

```python
Base.metadata.create_all(engine)   # collector/db.py → init_db()
```

SQLAlchemy sam generuje `CREATE TABLE ...` z definicji klas. Plik bazy i katalog `data/`
tworzą się automatycznie.

## Schemat — tabela `events`

Jeden wiersz = jedno trzęsienie ziemi. Klucz główny to **id zdarzenia z USGS**
(np. `us7000abcd`) — globalnie unikalny, więc duplikaty odpadają same.

| Kolumna | Typ | Opis |
|---|---|---|
| `id` | String (PK) | id zdarzenia USGS — naturalny klucz główny |
| `time` | DateTime (index) | czas zdarzenia w **UTC** (z epoch ms) |
| `updated` | DateTime / null | czas ostatniej aktualizacji rekordu |
| `place` | String / null | opis miejsca, np. „120 km S of …” |
| `latitude` | Float | szerokość geograficzna |
| `longitude` | Float | długość geograficzna |
| `depth_km` | Float / null | głębokość ogniska w km |
| `magnitude` | Float (index) / null | magnituda |
| `mag_type` | String / null | typ magnitudy (mb, ml, mw …) |
| `significance` | Integer / null | istotność zdarzenia (`sig`) |
| `alert` | String / null | poziom alertu: green / yellow / orange / red |
| `tsunami` | Boolean | flaga tsunami |
| `felt` | Integer / null | liczba zgłoszeń „odczułem” |
| `nst` | Integer / null | liczba stacji sejsmicznych |
| `gap` | Float / null | luka azymutalna |
| `rms` | Float / null | błąd RMS |
| `event_type` | String / null | „earthquake”, „quarry” … |
| `source_api` | String | „usgs” lub „emsc” |

Dodatkowo **indeks złożony** `idx_events_time_mag` na (`time`, `magnitude`) — przyspiesza
typowe zapytania dashboardu (zakres czasu + zakres magnitudy).

## Schemat — tabela `collection_runs`

Dziennik przebiegów zbierania — pozwala sprawdzić, czy zbieracz działa i ile zdarzeń pobrał.

| Kolumna | Typ | Opis |
|---|---|---|
| `id` | Integer (PK, autoincrement) | numer przebiegu |
| `run_at` | DateTime | czas przebiegu (domyślnie `now()`) |
| `events_fetched` | Integer | ile zdarzeń pobrano z API |
| `events_inserted` | Integer | ile faktycznie dodano (nowe) |
| `events_duplicate` | Integer | ile pominięto jako duplikaty |
| `window_start` / `window_end` | String | okno czasu zapytania |
| `notes` | String / null | np. „backfill --days 30” |

## Deduplikacja — jak działa

Przy zapisie ([collector/db.py](../collector/db.py) → `upsert_events`):

1. Sprawdzamy, które id już są w bazie (`select(Event.id).where(Event.id.in_(...))`).
2. Usuwamy duplikaty **wewnątrz** paczki (to samo id dwa razy w jednej odpowiedzi).
3. Wstawiamy `INSERT ... ON CONFLICT DO NOTHING` (dialekt SQLite, konstrukt ORM).
4. Zwracamy `(inserted, duplicate)`.

Dzięki temu ponowne odpytanie tego samego okna czasu nie tworzy duplikatów.

## Jak podejrzeć bazę

Przez ORM (zgodnie z zasadą projektu), np. policzyć zdarzenia:

```python
from collector.config import load_config, get_db_path
from collector.db import get_engine, get_sessionmaker
from collector.models import Event
from sqlalchemy import select, func

S = get_sessionmaker(get_engine(get_db_path(load_config())))
with S() as s:
    print("zdarzeń w bazie:", s.scalar(select(func.count(Event.id))))
```

Albo szybki podgląd tabel:

```python
from sqlalchemy import inspect
print(inspect(engine).get_table_names())   # ['collection_runs', 'events']
```

## Uwaga o raw SQL

Jedyne dosłowne stringi SQL w projekcie to `PRAGMA journal_mode=WAL` i
`PRAGMA foreign_keys=ON` w listenerze połączenia ([collector/db.py](../collector/db.py)).
To **konfiguracja silnika SQLite**, a nie dostęp do danych — wszystkie odczyty i zapisy
danych idą przez ORM.
