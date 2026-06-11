"""USGS FDSN earthquake API client.

Fetches earthquake events as GeoJSON and normalizes each feature into a flat
dict whose keys map 1:1 onto the :class:`~collector.models.Event` columns.

Design rules honored here:
- Never crash on a bad response: return ``None`` and log a warning instead.
- Always work in UTC; USGS returns epoch milliseconds.
- Every ``properties.get(...)`` / coordinate access is guarded — fields are
  frequently missing or null.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

import requests

logger = logging.getLogger(__name__)

USGS_BASE = "https://earthquake.usgs.gov/fdsnws/event/1/query"
EMSC_BASE = "https://www.seismicportal.eu/fdsnws/event/1/query"
DEFAULT_TIMEOUT = 30


def _ms_to_utc(ms: Any) -> datetime | None:
    """Convert epoch milliseconds to a timezone-aware UTC datetime.

    Returns ``None`` if the input is missing or not numeric.
    """
    if ms is None:
        return None
    try:
        return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)
    except (TypeError, ValueError, OSError, OverflowError):
        return None


def _to_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def normalize_feature(feature: dict[str, Any], source_api: str = "usgs") -> dict[str, Any] | None:
    """Normalize a single GeoJSON feature into an Event-shaped dict.

    Returns ``None`` if the feature lacks an id or usable coordinates, since
    those are required columns.
    """
    if not isinstance(feature, dict):
        return None

    event_id = feature.get("id")
    if not event_id:
        return None

    props = feature.get("properties") or {}
    geometry = feature.get("geometry") or {}
    coords = geometry.get("coordinates") or []

    # coordinates = [longitude, latitude, depth_km]
    longitude = _to_float(coords[0]) if len(coords) > 0 else None
    latitude = _to_float(coords[1]) if len(coords) > 1 else None
    depth_km = _to_float(coords[2]) if len(coords) > 2 else None

    if latitude is None or longitude is None:
        # Lat/lon are non-nullable; skip events we can't place.
        return None

    return {
        "id": event_id,
        "time": _ms_to_utc(props.get("time")),
        "updated": _ms_to_utc(props.get("updated")),
        "place": props.get("place"),
        "latitude": latitude,
        "longitude": longitude,
        "depth_km": depth_km,
        "magnitude": _to_float(props.get("mag")),
        "mag_type": props.get("magType"),
        "significance": _to_int(props.get("sig")),
        "alert": props.get("alert"),
        "tsunami": bool(props.get("tsunami")),
        "felt": _to_int(props.get("felt")),
        "nst": _to_int(props.get("nst")),
        "gap": _to_float(props.get("gap")),
        "rms": _to_float(props.get("rms")),
        "event_type": props.get("type"),
        "source_api": source_api,
    }


def _request_geojson(
    base_url: str,
    params: dict[str, Any],
    timeout: int,
    source_api: str,
) -> list[dict[str, Any]] | None:
    """Perform one FDSN request and return normalized dicts, or ``None`` on error."""
    query = {"format": "geojson", **params}
    try:
        response = requests.get(base_url, params=query, timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        logger.warning("FDSN request to %s failed: %s", base_url, exc)
        return None
    except ValueError as exc:  # JSON decoding error
        logger.warning("FDSN response from %s was not valid JSON: %s", base_url, exc)
        return None

    features = payload.get("features")
    if features is None:
        logger.warning("FDSN response from %s had no 'features' array", base_url)
        return None

    normalized: list[dict[str, Any]] = []
    for feature in features:
        item = normalize_feature(feature, source_api=source_api)
        if item is not None:
            normalized.append(item)
    return normalized


def fetch_events(
    params: dict[str, Any],
    *,
    base_url: str = USGS_BASE,
    timeout: int = DEFAULT_TIMEOUT,
    use_fallback: bool = False,
    fallback_url: str = EMSC_BASE,
) -> list[dict[str, Any]] | None:
    """Fetch and normalize earthquake events from the USGS FDSN endpoint.

    ``params`` may include: ``starttime``, ``endtime`` (ISO 8601 UTC),
    ``minmagnitude``, ``minlatitude``, ``maxlatitude``, ``minlongitude``,
    ``maxlongitude``, ``orderby``, ``limit``.

    Returns a list of normalized dicts, or ``None`` on any HTTP/JSON error.
    If ``use_fallback`` is set and USGS fails, retries against the EMSC endpoint.
    """
    result = _request_geojson(base_url, params, timeout, source_api="usgs")
    if result is not None:
        return result

    if use_fallback:
        logger.info("USGS failed; retrying against EMSC fallback endpoint")
        return _request_geojson(fallback_url, params, timeout, source_api="emsc")

    return None
