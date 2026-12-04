"""Tests de las APIs OpenMeteo con _get_json simulado: sin red en ningún test."""

import urllib.parse

import pytest

import weather
from weather import _fetch_daily_forecast, _fetch_temperature, _geocode_city

MEDELLIN = {
    "name": "Medellín",
    "country": "Colombia",
    "latitude": 6.245,
    "longitude": -75.57151,
}


class FakeJson:
    """Sustituto de _get_json que memoriza las urls solicitadas."""

    def __init__(self, payload):
        self.payload = payload
        self.urls: list[str] = []

    def __call__(self, url):
        self.urls.append(url)
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


def _capture(payload, monkeypatch):
    fake = FakeJson(payload)
    monkeypatch.setattr(weather, "_get_json", fake)
    return fake


def test_geocode_city_found(monkeypatch):
    _capture(
        {
            "results": [
                {
                    "name": "Medellín",
                    "country": "Colombia",
                    "latitude": 6.245,
                    "longitude": -75.57151,
                    "population": 2_000_000,
                }
            ]
        },
        monkeypatch,
    )
    assert _geocode_city("Medellín") == MEDELLIN


def test_geocode_city_without_results(monkeypatch):
    _capture({"results": []}, monkeypatch)
    assert _geocode_city("Atlantis") is None


def test_geocode_city_url_uses_es_language(monkeypatch):
    fake = _capture({"results": []}, monkeypatch)
    _geocode_city("Medellín")
    query = fake.urls[0].split("?", 1)[1]
    assert "language=es" in query


def test_fetch_temperature_returns_value(monkeypatch):
    _capture({"current": {"temperature_2m": 21.4}}, monkeypatch)
    assert _fetch_temperature(MEDELLIN, "C") == 21.4


def test_fetch_temperature_missing_field(monkeypatch):
    _capture({"current": {}}, monkeypatch)
    assert _fetch_temperature(MEDELLIN, "C") is None


@pytest.mark.parametrize(
    ("unit", "should_send"),
    [("F", True), ("C", False)],
)
def test_fetch_temperature_unit_param(monkeypatch, unit, should_send):
    fake = _capture({"current": {"temperature_2m": 20.0}}, monkeypatch)
    _fetch_temperature(MEDELLIN, unit)
    query = urllib.parse.parse_qs(fake.urls[0].split("?", 1)[1])
    assert ("temperature_unit" in query) == should_send


DAILY = {
    "time": ["2026-12-03", "2026-12-04"],
    "temperature_2m_max": [18.2, 17.9],
    "temperature_2m_min": [9.5, 9.1],
    "weather_code": [3, 61],
}


def test_fetch_daily_forecast_returns_daily_block(monkeypatch):
    fake = _capture({"daily": DAILY}, monkeypatch)
    forecast = _fetch_daily_forecast(MEDELLIN, "C")
    assert forecast == DAILY
    query = urllib.parse.parse_qs(fake.urls[0].split("?", 1)[1])
    assert query["forecast_days"] == ["7"]
    assert query["timezone"] == ["auto"]


def test_fetch_daily_forecast_without_daily_block(monkeypatch):
    _capture({}, monkeypatch)
    assert _fetch_daily_forecast(MEDELLIN, "C") is None


def test_fetch_daily_forecast_without_time_list(monkeypatch):
    _capture({"daily": {}}, monkeypatch)
    assert _fetch_daily_forecast(MEDELLIN, "C") is None
