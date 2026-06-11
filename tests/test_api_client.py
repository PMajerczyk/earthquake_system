"""Tests for the USGS API client and GeoJSON normalizer."""
from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import requests

from collector import api_client

SAMPLE_FEATURE = {
    "id": "us7000abcd",
    "properties": {
        "mag": 4.8,
        "place": "120 km S of Somewhere",
        "time": 1700000000000,
        "updated": 1700000100000,
        "felt": 12,
        "alert": "green",
        "tsunami": 0,
        "sig": 354,
        "magType": "mb",
        "type": "earthquake",
        "nst": 45,
        "gap": 78.0,
        "rms": 0.9,
    },
    "geometry": {"type": "Point", "coordinates": [-70.1, -23.5, 35.0]},
}

SAMPLE_GEOJSON = {"type": "FeatureCollection", "features": [SAMPLE_FEATURE]}


def _mock_response(json_data, status_code=200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = json_data
    resp.raise_for_status.return_value = None
    return resp


def test_ms_to_utc_converts_epoch_ms():
    dt = api_client._ms_to_utc(1700000000000)
    assert dt == datetime(2023, 11, 14, 22, 13, 20, tzinfo=timezone.utc)
    assert dt.tzinfo is timezone.utc


def test_ms_to_utc_none():
    assert api_client._ms_to_utc(None) is None
    assert api_client._ms_to_utc("not-a-number") is None


def test_normalize_feature_maps_fields():
    out = api_client.normalize_feature(SAMPLE_FEATURE)
    assert out["id"] == "us7000abcd"
    assert out["magnitude"] == 4.8
    assert out["place"] == "120 km S of Somewhere"
    assert out["latitude"] == -23.5
    assert out["longitude"] == -70.1
    assert out["depth_km"] == 35.0
    assert out["mag_type"] == "mb"
    assert out["significance"] == 354
    assert out["alert"] == "green"
    assert out["tsunami"] is False
    assert out["felt"] == 12
    assert out["nst"] == 45
    assert out["gap"] == 78.0
    assert out["rms"] == 0.9
    assert out["event_type"] == "earthquake"
    assert out["source_api"] == "usgs"
    assert out["time"] == datetime(2023, 11, 14, 22, 13, 20, tzinfo=timezone.utc)
    assert out["updated"] == datetime(2023, 11, 14, 22, 15, 0, tzinfo=timezone.utc)


def test_normalize_feature_tsunami_bool():
    f = {**SAMPLE_FEATURE, "properties": {**SAMPLE_FEATURE["properties"], "tsunami": 1}}
    assert api_client.normalize_feature(f)["tsunami"] is True


def test_normalize_feature_missing_fields_become_none():
    f = {
        "id": "us0001",
        "properties": {},
        "geometry": {"type": "Point", "coordinates": [10.0, 20.0]},
    }
    out = api_client.normalize_feature(f)
    assert out["magnitude"] is None
    assert out["depth_km"] is None
    assert out["alert"] is None
    assert out["felt"] is None
    assert out["place"] is None
    assert out["time"] is None
    assert out["tsunami"] is False
    assert out["latitude"] == 20.0
    assert out["longitude"] == 10.0


def test_normalize_feature_no_id_returns_none():
    assert api_client.normalize_feature({"properties": {}, "geometry": {}}) is None


def test_normalize_feature_no_coords_returns_none():
    f = {"id": "x", "properties": {}, "geometry": {"coordinates": []}}
    assert api_client.normalize_feature(f) is None


@patch("collector.api_client.requests.get")
def test_fetch_events_success(mock_get):
    mock_get.return_value = _mock_response(SAMPLE_GEOJSON)
    events = api_client.fetch_events({"starttime": "2023-11-01"})
    assert events is not None
    assert len(events) == 1
    assert events[0]["id"] == "us7000abcd"
    # format=geojson must always be passed.
    _, kwargs = mock_get.call_args
    assert kwargs["params"]["format"] == "geojson"


@patch("collector.api_client.requests.get")
def test_fetch_events_http_error_returns_none(mock_get):
    resp = MagicMock()
    resp.raise_for_status.side_effect = requests.HTTPError("500")
    mock_get.return_value = resp
    assert api_client.fetch_events({}) is None


@patch("collector.api_client.requests.get")
def test_fetch_events_network_error_returns_none(mock_get):
    mock_get.side_effect = requests.ConnectionError("no network")
    assert api_client.fetch_events({}) is None


@patch("collector.api_client.requests.get")
def test_fetch_events_bad_json_returns_none(mock_get):
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.side_effect = ValueError("bad json")
    mock_get.return_value = resp
    assert api_client.fetch_events({}) is None


@patch("collector.api_client.requests.get")
def test_fetch_events_fallback_to_emsc(mock_get):
    # First call (USGS) raises, second call (EMSC) succeeds.
    good = _mock_response(SAMPLE_GEOJSON)
    mock_get.side_effect = [requests.ConnectionError("usgs down"), good]
    events = api_client.fetch_events({}, use_fallback=True)
    assert events is not None
    assert events[0]["source_api"] == "emsc"
