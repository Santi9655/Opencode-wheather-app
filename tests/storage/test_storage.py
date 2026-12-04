"""Tests de persistencia: _load_data y _save_data sobre un archivo temporal."""

import json

import pytest

import weather
from weather import _load_data, _save_data


@pytest.fixture
def data_file(tmp_path, monkeypatch):
    """Redirige DATA_DIR/DATA_FILE a un archivo vacio de tmp_path."""
    path = tmp_path / "cities.json"
    monkeypatch.setattr(weather, "DATA_DIR", tmp_path)
    monkeypatch.setattr(weather, "DATA_FILE", path)
    return path


DEFAULT_STATE = {"unit": "C", "default": None, "cities": []}


def test_load_data_without_file_returns_defaults(data_file):
    assert _load_data() == DEFAULT_STATE


def test_load_data_corrupt_json_returns_defaults(data_file):
    data_file.write_text("{no es json", encoding="utf-8")
    assert _load_data() == DEFAULT_STATE


def test_load_data_fills_missing_keys(data_file):
    data_file.write_text(json.dumps({"unit": "F"}), encoding="utf-8")
    state = _load_data()
    assert state["unit"] == "F"
    assert state["default"] is None
    assert state["cities"] == []


def test_save_then_load_roundtrip(data_file):
    state = {
        "unit": "F",
        "default": "Medellín",
        "cities": [
            {
                "name": "Medellín",
                "country": "Colombia",
                "latitude": 6.245,
                "longitude": -75.57151,
            }
        ],
    }
    _save_data(state)
    assert _load_data() == state
