"""Tests de formateo: colores ANSI, unidad de grados, códigos WMO y fechas."""

import pytest

import weather
from weather import _format_day, _paint, _unit_symbol, _wmo_description


def test_paint_plain_text_without_terminal(monkeypatch):
    monkeypatch.setattr(weather, "_IS_TTY", False)
    assert _paint("hola", weather._CYAN) == "hola"


def test_paint_wraps_ansi_with_terminal(monkeypatch):
    monkeypatch.setattr(weather, "_IS_TTY", True)
    painted = _paint("hola", weather._CYAN)
    assert painted == "\x1b[96mhola\x1b[0m"


def test_unit_symbol_celsius():
    assert _unit_symbol("C") == "°C"


def test_unit_symbol_fahrenheit():
    assert _unit_symbol("F") == "°F"


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (0, "Despejado"),
        (2, "Parcialmente nublado"),
        (61, "Lluvia leve"),
        (95, "Tormenta eléctrica"),
    ],
)
def test_wmo_description_known_codes(code, expected):
    assert _wmo_description(code) == expected


def test_wmo_description_unknown_code():
    assert _wmo_description(42) == "Tiempo desconocido"


@pytest.mark.parametrize(
    ("iso_date", "expected"),
    [
        ("2026-12-03", "jue 03 dic"),
        ("2024-01-15", "lun 15 ene"),
    ],
)
def test_format_day_valid_iso(iso_date, expected):
    assert _format_day(iso_date) == expected


def test_format_day_invalid_date_passthrough():
    assert _format_day("no-es-fecha") == "no-es-fecha"
