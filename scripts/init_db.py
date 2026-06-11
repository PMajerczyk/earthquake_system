"""Create the database tables from the ORM models.

Usage: ``python scripts/init_db.py``
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from collector.config import get_db_path, load_config
from collector.db import get_engine, init_db


def main() -> None:
    config = load_config()
    db_path = get_db_path(config)
    engine = get_engine(db_path)
    init_db(engine)
    print(f"Initialized database and created tables at: {db_path}")


if __name__ == "__main__":
    main()
