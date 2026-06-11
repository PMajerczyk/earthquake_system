# 06 — Cheatsheet (1 strona)

## W jednym zdaniu
Zbieramy trzęsienia ziemi z **USGS API** → zapis do **SQLite przez ORM** → wizualizacja
na **Streamlit** (Plotly + Folium). Zero raw SQL.

## Uruchomienie (kolejność!)
```bash
pip install -r requirements.txt
python scripts/init_db.py            # 1. tabele z modeli ORM
python scripts/backfill.py --days 30 # 2. historia (dashboard ma dane od razu)
python -m collector.scheduler        # 3. zbieracz na żywo (co 20 min) — Terminal A
streamlit run dashboard/app.py       # 4. dashboard — Terminal B
pytest tests/ -v                     # testy (bez sieci)
```
> Na tej maszynie poprzedzaj komendy `PYTHONPATH= ` (czyści wadliwy plugin z ROS).

## Stack
Python 3.10+ · SQLAlchemy 2.0 (ORM) · SQLite (WAL) · APScheduler · requests ·
Streamlit · Plotly · Folium · PyYAML · pytest

## Tabele
- **events** — jedno zdarzenie/wiersz; PK = `id` z USGS; indeks (`time`,`magnitude`).
- **collection_runs** — dziennik przebiegów (fetched / inserted / duplicate).

## Kluczowe pliki
| Plik | Rola |
|---|---|
| `collector/models.py` | modele ORM (schemat) |
| `collector/api_client.py` | klient USGS + normalizacja GeoJSON |
| `collector/db.py` | engine, sesje, `upsert_events`, WAL |
| `collector/scheduler.py` | `collect_recent()` co 20 min |
| `scripts/backfill.py` | import historii (dzień po dniu) |
| `dashboard/app.py` | filtry + 3 zakładki |
| `dashboard/data_loader.py` | zapytania ORM → DataFrame |
| `dashboard/views/*` | time_series / quantitative / spatial |

## Fakty na obronę
- **ORM only:** dane przez `select()`, `func`, `insert().on_conflict_do_nothing()`.
  Raw SQL tylko w `PRAGMA WAL/foreign_keys` (konfiguracja silnika, nie dane).
- **Klucz główny = id USGS** → deduplikacja „wstaw, przy konflikcie nic”.
- **Czas zawsze UTC** (epoch ms → `datetime` przez `_ms_to_utc`).
- **Nigdy nie crashuje** na złej odpowiedzi → klient zwraca `None`, loguje warning.
- **WAL** → zbieracz pisze, dashboard czyta równolegle.
- **6 filtrów:** data, region/bbox, magnituda, głębokość, agregacja, alert+istotność.
- **Backfill paginuje dzień po dniu** bo USGS = max 20000 rekordów/zapytanie.

## 3 kategorie analizy
- **Czasowa** — liczba zdarzeń + średnia magnituda + krzywa skumulowana (energia: log10 E = 1.5·M + 4.8).
- **Ilościowa** — statystyki, histogramy, box plot, scatter głębokość–magnituda.
- **Przestrzenna** — mapa Folium (markery + heatmapa ważona magnitudą).

## Źródła danych
USGS FDSN (główne, GeoJSON, bez klucza) · EMSC (fallback, ten sam interfejs).
