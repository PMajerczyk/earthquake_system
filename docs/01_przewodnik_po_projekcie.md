# 01 — Przewodnik po projekcie

## Po co to jest

System **automatycznie zbiera dane o trzęsieniach ziemi** z publicznego API USGS,
zapisuje je do bazy i pokazuje na interaktywnym dashboardzie. Dane sejsmiczne wybrano,
bo są darmowe, aktualizowane niemal na żywo, nie wymagają logowania i naturalnie
pokrywają **trzy wymagane kategorie analizy**:

- **szeregi czasowe** — aktywność sejsmiczna w czasie,
- **analiza ilościowa** — wartości liczbowe: magnituda, głębokość, istotność,
- **analiza przestrzenna** — każde zdarzenie ma współrzędne geograficzne.

## Architektura — 4 warstwy

```
   USGS Earthquake API (GeoJSON, FDSN)
              │  requests
              ▼
   ┌──────────────────────┐
   │  ZBIERACZ (collector) │   api_client.py  → normalizacja GeoJSON → dict
   │                       │   scheduler.py   → co 20 min (APScheduler)
   └──────────┬───────────┘
              │  ORM (SQLAlchemy)  — upsert_events()
              ▼
   ┌──────────────────────┐
   │  BAZA  SQLite (WAL)   │   tabele: events, collection_runs
   └──────────┬───────────┘
              │  ORM (select / func)  — data_loader.py
              ▼
   ┌──────────────────────┐
   │ DASHBOARD (Streamlit) │   3 zakładki: time_series / quantitative / spatial
   │                       │   wykresy Plotly + mapy Folium
   └──────────────────────┘
```

1. **Zbieracz** — skrypt Pythona odpytujący API USGS według harmonogramu i wstawiający
   zdarzenia do bazy przez ORM.
2. **Baza** — SQLite (lekka, plikowa, bez serwera), dostępna **wyłącznie przez SQLAlchemy ORM**.
3. **Warstwa ORM** — modele deklaratywne mapują klasy Pythona na tabele; wszystkie zapisy
   i zapytania dashboardu są wyrażone jako zapytania ORM, nie jako ręczny SQL.
4. **Warstwa wizualizacji** — aplikacja Streamlit z interaktywnymi wykresami i mapami.

## Przepływ danych (krok po kroku)

1. **`init_db.py`** tworzy tabele z modeli ORM (`Base.metadata.create_all`).
2. **`backfill.py`** jednorazowo pobiera historię (np. 30 dni), paginując dzień po dniu.
3. **`scheduler.py`** uruchamia `collect_recent()`: liczy okno czasu (ostatnie 2h),
   woła `fetch_events()`, normalizuje wynik i robi `upsert_events()`. Każdy przebieg
   zapisuje wiersz w `collection_runs`.
4. **`dashboard/app.py`** czyta z bazy przez `data_loader.py` (zapytania ORM →
   pandas DataFrame) i rysuje wykresy/mapy zależne od filtrów z paska bocznego.

## Najważniejsze decyzje projektowe

| Decyzja | Dlaczego |
|---|---|
| **SQLite** | Plikowa, zero konfiguracji serwera, idealna na projekt zaliczeniowy. |
| **ORM, zero raw SQL** | Główne wymaganie projektu — bezpieczeństwo typów, czytelność, przenośność. |
| **id zdarzenia USGS jako klucz główny** | Globalnie unikalny → deduplikacja jest trywialna (upsert „do nothing”). |
| **Czas w UTC** | USGS zwraca epoch ms; przechowujemy `datetime` w UTC, lokalizujemy dopiero przy wyświetlaniu. |
| **Tryb WAL w SQLite** | Zbieracz może pisać w tym samym czasie, gdy dashboard czyta. |
| **Fallback EMSC** | Gdy USGS nie odpowiada, można odpytać europejski endpoint EMSC (ten sam format FDSN). |

## Źródło danych

- **Główne:** USGS Earthquake Catalog API (FDSN Event Web Service), format GeoJSON,
  bez klucza API: `https://earthquake.usgs.gov/fdsnws/event/1/query`
- **Zapasowe:** EMSC `https://www.seismicportal.eu/fdsnws/event/1/query` (ten sam interfejs).

Zbierane pola: id, miejsce, typ, czas (UTC), lat/lon/głębokość, magnituda i jej typ,
istotność (`sig`), liczba stacji (`nst`), `gap`, `rms`, poziom alertu, flaga tsunami,
liczba zgłoszeń „felt”.

## Co dalej w dokumentacji

- Baza i schemat → [02_baza_danych_od_zera.md](02_baza_danych_od_zera.md)
- Pytania na obronę → [03_sciaga_na_obrone.md](03_sciaga_na_obrone.md)
- Mapa kodu → [04_kluczowe_miejsca_w_kodzie.md](04_kluczowe_miejsca_w_kodzie.md)
- ORM w szczegółach → [05_sqlalchemy_orm.md](05_sqlalchemy_orm.md)
- Obsługa aplikacji → [app.md](app.md)
