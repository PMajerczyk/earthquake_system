# 05 — SQLAlchemy ORM

Dokument tłumaczy, **jak** używamy ORM i **dlaczego bez surowego SQL** — to główne
wymaganie projektu.

## Czym jest ORM

ORM (Object-Relational Mapping) to warstwa, która mapuje **klasy Pythona na tabele**
i **obiekty na wiersze**. Zamiast pisać `SELECT * FROM events WHERE ...`, piszemy
zapytania w Pythonie operujące na klasie `Event`. SQLAlchemy tłumaczy je na SQL.

Korzyści:
- bezpieczeństwo typów i podpowiedzi w edytorze,
- brak ryzyka SQL injection,
- przenośność między silnikami baz,
- jedno źródło prawdy o schemacie (modele).

## Modele deklaratywne (SQLAlchemy 2.0)

[collector/models.py](../collector/models.py) używa nowoczesnego stylu 2.0 z `Mapped` i
`mapped_column`:

```python
class Base(DeclarativeBase):
    pass

class Event(Base):
    __tablename__ = "events"
    id: Mapped[str] = mapped_column(String, primary_key=True)
    time: Mapped[datetime] = mapped_column(DateTime, index=True)
    magnitude: Mapped[float | None] = mapped_column(Float, index=True)
    ...
```

- `Mapped[...]` opisuje typ atrybutu (w tym nullowalność przez `| None`).
- `mapped_column(...)` opisuje kolumnę (typ SQL, PK, indeks, default).
- Schemat tworzy `Base.metadata.create_all(engine)` — patrz `init_db()`.

## Engine i sesje

[collector/db.py](../collector/db.py):

```python
engine = create_engine(f"sqlite:///{db_path}")   # połączenie z bazą
Session = sessionmaker(bind=engine)              # fabryka sesji
```

**Sesja** to jednostka pracy: w jej obrębie czytamy/zapisujemy obiekty, a `commit()`
utrwala zmiany. Zawsze używamy sesji jako menedżera kontekstu (krótkie życie, gwarancja zamknięcia):

```python
with Session() as session:
    ...
    session.commit()
```

WAL i klucze obce włącza listener `@event.listens_for(engine, "connect")`.

## Zapis z deduplikacją — `upsert_events`

```python
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

stmt = sqlite_insert(Event).values(rows).on_conflict_do_nothing(index_elements=["id"])
session.execute(stmt)
session.commit()
```

To wciąż ORM — używamy konstruktu `insert` z dialektu SQLite, nie ręcznego stringa SQL.
Przy konflikcie klucza głównego (`id`) wiersz jest po prostu pomijany. Liczbę dodanych
i pominiętych liczymy, sprawdzając wcześniej istniejące id:

```python
existing = session.scalars(select(Event.id).where(Event.id.in_(incoming_ids))).all()
```

## Odczyt dla dashboardu — `select()` + `func`

[dashboard/data_loader.py](../dashboard/data_loader.py) buduje zapytania dynamicznie z filtrów:

```python
stmt = select(Event).order_by(Event.time)
stmt = stmt.where(Event.time >= start, Event.time <= end)
stmt = stmt.where(Event.magnitude >= lo, Event.magnitude <= hi)
events = session.scalars(stmt).all()
```

Agregacja (kubełkowanie czasu) używa funkcji SQL przez `func`:

```python
bucket = func.strftime("%Y-%m-%d", Event.time).label("bucket")
stmt = (
    select(bucket,
           func.count(Event.id),
           func.avg(Event.magnitude),
           func.max(Event.magnitude),
           func.min(Event.magnitude))
    .group_by(bucket)
    .order_by(bucket)
)
```

Granice suwaków to `func.min` / `func.max`:

```python
lo, hi = session.execute(select(func.min(Event.magnitude), func.max(Event.magnitude))).one()
```

## Mapowanie etykiet UI na atrybuty modelu

Zamiast operować nazwami kolumn jako stringami, trzymamy mapę na **atrybuty modelu**:

```python
PARAM_COLUMNS = {
    "magnitude": Event.magnitude,
    "depth": Event.depth_km,
    "significance": Event.significance,
    ...
}
```

Dzięki temu filtry i wykresy odwołują się do modelu, nie do „magicznych” stringów.

## Gdzie jest (dozwolony) raw SQL

Jedyne dosłowne SQL-e to dwa `PRAGMA` w listenerze połączenia:

```python
cursor.execute("PRAGMA journal_mode=WAL")
cursor.execute("PRAGMA foreign_keys=ON")
```

To **konfiguracja silnika SQLite**, a nie dostęp do danych. Cała logika odczytu i zapisu
danych pozostaje w ORM. To ważne rozróżnienie przy obronie.

## Najczęstsze pułapki

- **Czas:** zawsze konwertuj epoch ms na `datetime` w UTC przy wczytywaniu.
- **`expire_on_commit=False`** w `sessionmaker` — pozwala czytać atrybuty obiektu po
  zamknięciu sesji (przydatne, gdy zwracamy obiekty na zewnątrz).
- **Krótkie sesje** — otwieraj `with Session() as s:` wokół pojedynczej operacji,
  nie trzymaj globalnej otwartej sesji.
