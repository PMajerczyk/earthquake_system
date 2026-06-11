# 03 — Ściąga na obronę (pytania i odpowiedzi)

Najczęstsze pytania prowadzącego i krótkie, konkretne odpowiedzi.

## Ogólne

**Q: O czym jest projekt?**
System zbiera dane o trzęsieniach ziemi z API USGS, zapisuje do SQLite przez ORM
i pokazuje na dashboardzie Streamlit (wykresy + mapy). Pokrywa analizę czasową,
ilościową i przestrzenną.

**Q: Dlaczego akurat trzęsienia ziemi?**
Dane są darmowe, bez klucza API, aktualizowane na żywo i mają naturalnie wszystkie trzy
wymiary analizy: czas, wartości liczbowe i lokalizację geograficzną.

**Q: Skąd dane?**
USGS Earthquake Catalog API (FDSN, format GeoJSON). Zapasowo EMSC — ten sam interfejs FDSN.

## Baza i ORM

**Q: Dlaczego SQLite?**
Lekka, plikowa, nie wymaga serwera. Wystarczająca dla dziesiątek tysięcy rekordów.

**Q: Co to jest ORM i dlaczego go używacie?**
ORM (Object-Relational Mapping) mapuje klasy Pythona na tabele. Piszemy obiekty i
zapytania w Pythonie zamiast SQL-a. Zalety: bezpieczeństwo typów, czytelność, brak ryzyka
SQL injection, przenośność między bazami. To główne wymaganie projektu.

**Q: Naprawdę nie ma żadnego SQL?**
Cały dostęp do **danych** idzie przez `select()`, `func`, modele i konstrukt
`insert().on_conflict_do_nothing()`. Jedyne stringi SQL to dwa `PRAGMA` ustawiające
tryb WAL i klucze obce — to konfiguracja silnika, nie zapytania o dane.

**Q: Jak wygląda klucz główny i po co taki wybór?**
Kluczem głównym tabeli `events` jest **id zdarzenia z USGS** (np. `us7000abcd`).
Jest globalnie unikalny, więc deduplikacja sprowadza się do „wstaw, a przy konflikcie nic nie rób”.

**Q: Jak obsługujecie duplikaty?**
`upsert_events()` sprawdza istniejące id, deduplikuje paczkę i robi
`INSERT ... ON CONFLICT DO NOTHING`. Zwraca liczbę dodanych i pominiętych.

**Q: Co to tryb WAL?**
Write-Ahead Logging w SQLite — pozwala zbieraczowi pisać, gdy dashboard czyta,
bez wzajemnego blokowania.

## Czas i dane

**Q: W jakiej strefie czasu trzymacie dane?**
Zawsze **UTC**. USGS zwraca czas jako epoch w milisekundach; konwertujemy na
`datetime` w UTC funkcją `_ms_to_utc`. Wyświetlanie może lokalizować, magazyn zostaje w UTC.

**Q: Co, jeśli API zwróci błąd albo brak pola?**
Klient nigdy się nie wywala: przy błędzie HTTP/JSON zwraca `None` i loguje ostrzeżenie.
Każdy odczyt pola jest „obroniony” (`.get(...)`) — brakujące pola stają się `None`.

**Q: Co to jest backfill?**
Jednorazowe załadowanie historii (np. 30 dni), żeby dashboard miał dane od razu.
Paginujemy dzień po dniu, bo USGS ogranicza wynik do 20000 rekordów na zapytanie.

## Zbieranie

**Q: Jak często zbierane są dane?**
Co 20 minut (konfigurowalne w `config.yaml`). Każdy przebieg odpytuje ostatnie 2h,
więc nawet jeśli jeden przebieg przepadnie, następny nadrobi.

**Q: Czym jest APScheduler?**
Biblioteka do harmonogramowania zadań. Używamy `BlockingScheduler` w strefie UTC,
który uruchamia `collect_recent()` raz na starcie i potem co interwał.

**Q: Po co tabela collection_runs?**
To dziennik przebiegów — widać, ile zdarzeń pobrano, dodano i pominięto, oraz kiedy.
Przydatne do diagnostyki, że zbieracz żyje.

## Dashboard

**Q: Jakie są zakładki i analizy?**
Trzy: **szeregi czasowe** (liczba zdarzeń + średnia magnituda + krzywa skumulowana),
**analiza ilościowa** (statystyki, histogramy, box plot, scatter głębokość–magnituda),
**analiza przestrzenna** (mapa Folium z markerami + heatmapa).

**Q: Ile filtrów ma dashboard?**
Co najmniej 6: zakres dat, region/bounding box, zakres magnitudy, zakres głębokości,
poziom agregacji (godzina/dzień/tydzień/miesiąc) oraz poziom alertu + min. istotność.

**Q: Jak dashboard czyta z bazy?**
Przez `dashboard/data_loader.py` — buduje zapytania `select(Event).where(...)` z filtrów
i zwraca pandas DataFrame. Agregacja używa `func.strftime` do kubełkowania czasu.

**Q: Skąd „energia skumulowana” na wykresie?**
Z wzoru Gutenberga-Richtera: log10(E) = 1.5·M + 4.8. Sumujemy energię kolejnych zdarzeń.

## Testy

**Q: Co testujecie i jak?**
- `test_api_client.py` — mockuje `requests.get`, sprawdza normalizację GeoJSON
  (epoch ms → UTC, współrzędne → lat/lon/głębokość, brakujące pola → None, tsunami 0/1 → bool)
  oraz że błędy zwracają `None`.
- `test_db.py` — baza SQLite **w pamięci**, sprawdza wstawianie, deduplikację po id
  i logowanie przebiegów.

Testy nie wymagają sieci (mocki + baza w pamięci). Uruchomienie: `pytest tests/ -v`.
