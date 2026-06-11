# app — Przewodnik po aplikacji

Jak używać dashboardu: uruchomienie, pasek filtrów i trzy zakładki analiz.

## Uruchomienie

```bash
streamlit run dashboard/app.py
```

Aplikacja otworzy się w przeglądarce pod `http://localhost:8501`. Czyta z tej samej bazy,
do której pisze zbieracz — dane odświeżają się po ponownym przeładowaniu/zmianie filtra.

> Żeby były jakiekolwiek dane, wcześniej uruchom `init_db.py` i `backfill.py`
> (zob. [README](../README.md)).

## Pasek boczny — filtry globalne

Filtry z lewego paska **działają na wszystkie trzy zakładki naraz**. Po zmianie filtra
Streamlit automatycznie przelicza wykresy.

| Filtr | Co robi |
|---|---|
| **Date range** | Zakres dat zdarzeń. Domyślnie ostatnie 14 dni. |
| **Region preset** | Gotowy region: World / Europe / Mediterranean / Japan / California. |
| **Custom bounding box** | Zaznacz, by zamiast presetu podać własne granice lat/lon. |
| **Magnitude range** | Suwak min–max magnitudy. Zakres dopasowany do danych w bazie. |
| **Depth range (km)** | Suwak min–max głębokości ogniska. |
| **Aggregation level** | Kubełkowanie czasu: raw / hourly / daily / weekly / monthly. |
| **Alert level** | Wielokrotny wybór: none / green / yellow / orange / red. Pusty = wszystkie. |
| **Min significance** | Minimalna istotność zdarzenia (`sig`). |

**Wskazówka:** zacznij od szerokich filtrów (World, ostatnie 14 dni), a potem zawężaj.
Jeśli widzisz „No events match the current filters”, filtry są za wąskie.

## Zakładka 1 — 📈 Time Series (szeregi czasowe)

Pokazuje **aktywność sejsmiczną w czasie**.

- **Słupki + linia:** słupki = liczba zdarzeń w kubełku czasu, linia (druga oś) =
  średnia magnituda w tym kubełku. Granularność zależy od „Aggregation level”.
- **Krzywa skumulowana:** narastająca liczba zdarzeń oraz narastająca **energia**
  (z wzoru Gutenberga-Richtera: log10 E = 1.5·M + 4.8). Strome odcinki = okresy
  wzmożonej aktywności / silne wstrząsy.
- **Rozwijana tabela** z danymi agregatu pod wykresami.

Jak czytać: nagły słupek przy niskiej średniej magnitudzie = rój słabych wstrząsów;
wysoki skok energii = pojedyncze silne trzęsienie.

## Zakładka 2 — 📊 Quantitative (analiza ilościowa)

Skupia się na **rozkładach wartości liczbowych**.

- **Tabela statystyk:** count, mean, std, min, max dla magnitudy i głębokości.
- **Histogram magnitudy** — ile zdarzeń w danym przedziale magnitud.
- **Histogram głębokości** — rozkład głębokości ognisk.
- **Box plot wg typu magnitudy (`mag_type`)** — mediana, kwartyle, wartości odstające.
- **Scatter głębokość → magnituda**, kolor wg poziomu alertu — czy płytsze wstrząsy
  bywają silniejsze, gdzie są zdarzenia z alertem.

## Zakładka 3 — 🗺️ Spatial (analiza przestrzenna)

Pokazuje **gdzie** występują zdarzenia, na interaktywnej mapie Folium.

- **Markery kołowe:** jeden na zdarzenie, **promień ~ magnituda**.
- **Przełącznik „Color markers by”:**
  - `depth` — kolor wg głębokości (płytkie ciepłe, głębokie chłodne),
  - `alert` — kolor wg poziomu alertu (green/yellow/orange/red).
- **Heatmapa** — gęstość zdarzeń ważona magnitudą (warstwa do włączenia w kontrolce warstw).
- **Popup** po kliknięciu markera: miejsce, magnituda, głębokość, czas (UTC), alert.

Mapa centruje się na wybranym regionie (lub na średniej współrzędnych przy custom bbox).

## Typowe scenariusze

- **„Pokaż silne trzęsienia w Japonii z ostatniego miesiąca”** → Region: Japan,
  Date range: ostatnie 30 dni, Magnitude: od ~5.0. Zajrzyj do zakładki Spatial i Time Series.
- **„Czy płytkie wstrząsy są silniejsze?”** → zakładka Quantitative, scatter głębokość–magnituda.
- **„Kiedy był rój wstrząsów?”** → Time Series, agregacja `daily`/`hourly`, patrz na słupki.

## Gdy aplikacja świeci pustką

1. Czy uruchomiłeś `backfill.py`? Bez tego baza jest pusta.
2. Czy filtry nie są za wąskie (np. magnituda 6+ w spokojnym tygodniu)?
3. Czy zakres dat obejmuje okres, z którego masz dane?
