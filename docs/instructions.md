# instructions — Szybki start

Najkrótsza instrukcja uruchomienia. Pełny opis: [../README.md](../README.md).

## 1. Instalacja
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Uruchomienie (kolejność jest ważna)
```bash
python scripts/init_db.py            # tabele z modeli ORM
python scripts/backfill.py --days 30 # historia, żeby dashboard miał dane
python -m collector.scheduler        # Terminal A — zbieracz na żywo
streamlit run dashboard/app.py       # Terminal B — dashboard (http://localhost:8501)
```

## 3. Testy
```bash
pytest tests/ -v
```

> **Ta maszyna:** poprzedzaj komendy `PYTHONPATH= ` (czyści wadliwy plugin z ROS),
> np. `PYTHONPATH= python scripts/init_db.py`.

## Spis dokumentacji
| Plik | Zawartość |
|---|---|
| [01_przewodnik_po_projekcie.md](01_przewodnik_po_projekcie.md) | architektura, przepływ danych |
| [02_baza_danych_od_zera.md](02_baza_danych_od_zera.md) | baza, schemat, WAL, deduplikacja |
| [03_sciaga_na_obrone.md](03_sciaga_na_obrone.md) | pytania i odpowiedzi na obronę |
| [04_kluczowe_miejsca_w_kodzie.md](04_kluczowe_miejsca_w_kodzie.md) | mapa kodu |
| [05_sqlalchemy_orm.md](05_sqlalchemy_orm.md) | ORM, dlaczego bez raw SQL |
| [06_cheatsheet_1_strona.md](06_cheatsheet_1_strona.md) | ściąga na jedną stronę |
| [app.md](app.md) | przewodnik po aplikacji (zakładki, filtry) |
