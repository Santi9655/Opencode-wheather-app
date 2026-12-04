"""Tests del menú y de los renders: consola simulada, sin red ni archivo real."""

import urllib.error

import pytest

import weather
from weather import _show_forecast, main


@pytest.fixture
def empty_state(tmp_path, monkeypatch):
    """Sesión con archivo de datos inexistente: estado default, cero ciudades."""
    missing = tmp_path / "cities.json"
    monkeypatch.setattr(weather, "DATA_DIR", tmp_path)
    monkeypatch.setattr(weather, "DATA_FILE", missing)
    return {"unit": "C", "default": None, "cities": []}


def _run_menu(monkeypatch, options):
    """Ejecuta main() alimentando input con la secuencia de opciones dada."""
    answers = iter(options)

    def fake_input(_prompt=""):
        return next(answers)

    monkeypatch.setattr("builtins.input", fake_input)
    main()


def test_menu_option6_without_cities(empty_state, monkeypatch, capsys):
    _run_menu(monkeypatch, ["6", "9"])
    out = capsys.readouterr().out
    assert "No hay ciudades guardadas" in out
    assert "¡Hasta luego!" in out


def test_menu_invalid_option(empty_state, monkeypatch, capsys):
    _run_menu(monkeypatch, ["99", "9"])
    out = capsys.readouterr().out
    assert "no es una opción válida" in out


def test_menu_option6_lists_forecast(empty_state, monkeypatch, capsys):
    empty_state["cities"].append(
        {
            "name": "Medellín",
            "country": "Colombia",
            "latitude": 6.245,
            "longitude": -75.57151,
        }
    )

    def fake_json(url):
        return {
            "daily": {
                "time": ["2026-12-03"],
                "temperature_2m_max": [18.2],
                "temperature_2m_min": [9.5],
                "weather_code": [3],
            }
        }

    monkeypatch.setattr(weather, "_get_json", fake_json)
    weather._save_data(empty_state)
    _run_menu(monkeypatch, ["6", "9"])
    out = capsys.readouterr().out
    assert "Pronóstico para Medellín" in out
    assert "jue 03 dic" in out
    assert "9.5 / 18.2°C" in out
    assert "Nublado" in out


def _city():
    return {
        "name": "Medellín",
        "country": "Colombia",
        "latitude": 6.245,
        "longitude": -75.57151,
    }


def test_show_forecast_network_failure(capsys, monkeypatch):
    def broken(city, unit):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(weather, "_fetch_daily_forecast", broken)
    _show_forecast({"unit": "C"}, _city())
    out = capsys.readouterr().out
    assert "No se pudo consultar Medellín" in out


def test_show_forecast_missing_daily_block(capsys, monkeypatch):
    monkeypatch.setattr(weather, "_fetch_daily_forecast", lambda city, unit: None)
    _show_forecast({"unit": "C"}, _city())
    out = capsys.readouterr().out
    assert "OpenMeteo no reporta pronóstico para Medellín" in out


def test_show_forecast_success(capsys, monkeypatch):
    monkeypatch.setattr(
        weather,
        "_fetch_daily_forecast",
        lambda city, unit: {
            "time": ["2026-12-04"],
            "temperature_2m_max": [17.9],
            "temperature_2m_min": [8.1],
            "weather_code": [61],
        },
    )
    _show_forecast({"unit": "C"}, _city())
    out = capsys.readouterr().out
    assert "Pronóstico para Medellín, Colombia" in out
    assert "vie 04 dic" in out
    assert "8.1 / 17.9°C" in out
    assert "Lluvia leve" in out
