# 🌍 Global Earthquake Monitor

System automatycznego zbierania i wizualizacji danych o trzęsieniach ziemi z publicznego
API **USGS Earthquake**. Dane są pobierane cyklicznie, zapisywane do bazy **SQLite**
wyłącznie przez **ORM (SQLAlchemy 2.0)** i prezentowane na interaktywnym dashboardzie
**Streamlit** (wykresy **Plotly**, mapy **Folium**).

Projekt pokrywa trzy kategorie analizy: **szeregi czasowe**, **analizę ilościową** i **analizę przestrzenną**.

**Zespół:** Paweł Majerczyk, Jakub Gicala

---

## Stack technologiczny

| Warstwa | Technologia |
|---|---|
| Język | Python 3.10+ |
| Harmonogram | APScheduler |
| Baza danych | SQLite (tryb WAL) |
| **ORM** | **SQLAlchemy 2.0** (modele deklaratywne, `Mapped` / `mapped_column`) |
| Klient HTTP | requests |
| Dashboard | Streamlit |
| Wykresy | Plotly |
| Mapy | Folium + streamlit-folium |
| Konfiguracja | PyYAML (+ python-dotenv) |
| Testy | pytest |

> **Kluczowa zasada projektu:** każdy odczyt i zapis do bazy idzie przez ORM —
> w kodzie **nie ma ręcznie pisanych zapytań SQL**.

---

## Instalacja

```bash
# 1. Utwórz i aktywuj wirtualne środowisko
python3 -m venv .venv
source .venv/bin/activate

# 2. Zainstaluj zależności
pip install -r requirements.txt
```

USGS **nie wymaga klucza API** — żadnej konfiguracji sekretów nie trzeba. Plik `.env`
jest opcjonalny (np. nadpisanie ścieżki bazy przez `EARTHQUAKE_DB_PATH`).

---

## Uruchomienie

Kolejność jest istotna — najpierw tworzymy bazę, potem ładujemy historię, dopiero potem
uruchamiamy zbieracz i dashboard.

```bash
# 1. Utwórz tabele z modeli ORM
python scripts/init_db.py

# 2. Załaduj historię (ostatnie 30 dni), żeby dashboard miał od razu dane
python scripts/backfill.py --days 30

# 3. Terminal A — zbieracz na żywo (co 20 min). Zostaw uruchomiony.
python -m collector.scheduler

# 4. Terminal B — dashboard
streamlit run dashboard/app.py
```

Dashboard otworzy się w przeglądarce pod adresem `http://localhost:8501`.

> **Uwaga (ta maszyna):** jeśli w środowisku jest ustawiony `PYTHONPATH` wskazujący na
> ROS, poprzedź każdą komendę `PYTHONPATH= ` (np. `PYTHONPATH= python scripts/init_db.py`).
> Czyści to zmienną, która wstrzykuje uszkodzony plugin pytest/launch.

---

## Testy

```bash
pytest tests/ -v
```

Testy używają mocków `requests` (klient API) oraz bazy SQLite w pamięci (warstwa DB),
więc **nie wymagają sieci**.

---

## Struktura projektu

```
earthquake_system/
├── config.yaml             # ustawienia zbierania, presety regionów, progi
├── requirements.txt
├── data/earthquakes.db     # baza SQLite (tworzona automatycznie)
├── collector/              # zbieranie danych
│   ├── api_client.py       # klient USGS FDSN + normalizacja GeoJSON → dict
│   ├── models.py           # modele ORM (Base, Event, CollectionRun)
│   ├── db.py               # engine, sesje, upsert, logowanie przebiegów
│   ├── config.py           # ładowanie config.yaml / ścieżki bazy
│   └── scheduler.py        # zadanie APScheduler (collect_recent)
├── dashboard/              # warstwa wizualizacji (Streamlit)
│   ├── app.py              # punkt wejścia + filtry w sidebarze
│   ├── data_loader.py      # zapytania ORM zwracające pandas DataFrame
│   └── views/              # time_series.py, quantitative.py, spatial.py
├── scripts/
│   ├── init_db.py          # tworzenie tabel
│   └── backfill.py         # jednorazowy import historii
├── tests/                  # test_api_client.py, test_db.py
└── docs/                   # dokumentacja po polsku (zob. docs/01_…)
```

---

## Dokumentacja

W folderze [docs/](docs/) znajduje się szczegółowa dokumentacja po polsku:

- [01_przewodnik_po_projekcie.md](docs/01_przewodnik_po_projekcie.md) — co i jak, architektura, przepływ danych
- [02_baza_danych_od_zera.md](docs/02_baza_danych_od_zera.md) — baza krok po kroku, schemat, tryb WAL
- [03_sciaga_na_obrone.md](docs/03_sciaga_na_obrone.md) — pytania i odpowiedzi na obronę
- [04_kluczowe_miejsca_w_kodzie.md](docs/04_kluczowe_miejsca_w_kodzie.md) — gdzie co jest w kodzie
- [05_sqlalchemy_orm.md](docs/05_sqlalchemy_orm.md) — jak działa ORM, dlaczego bez raw SQL
- [06_cheatsheet_1_strona.md](docs/06_cheatsheet_1_strona.md) — ściąga na jedną stronę
- [app.md](docs/app.md) — przewodnik po aplikacji (zakładki, filtry, jak czytać wykresy)
