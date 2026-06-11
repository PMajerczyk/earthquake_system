"""Configuration loading helpers.

Reads ``config.yaml`` (and optional ``.env`` overrides) so that no module needs
to hardcode paths or thresholds. The DB path in particular must always come from
config, per the project rules.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

# Project root = parent of this file's package directory.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"

load_dotenv(PROJECT_ROOT / ".env")


@lru_cache(maxsize=None)
def load_config(path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    """Load and cache the YAML config as a plain dict."""
    config_path = Path(path) if path else DEFAULT_CONFIG_PATH
    with open(config_path, "r", encoding="utf-8") as fh:
        config = yaml.safe_load(fh)
    return config


def get_db_path(config: dict[str, Any] | None = None) -> str:
    """Resolve the SQLite DB path.

    Order of precedence: ``EARTHQUAKE_DB_PATH`` env override, then config.yaml.
    Relative paths are resolved against the project root.
    """
    env_override = os.getenv("EARTHQUAKE_DB_PATH")
    if env_override:
        raw = env_override
    else:
        config = config or load_config()
        raw = config["database"]["path"]

    db_path = Path(raw)
    if not db_path.is_absolute():
        db_path = PROJECT_ROOT / db_path
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return str(db_path)
