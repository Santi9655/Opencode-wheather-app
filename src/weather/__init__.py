"""Weather CLI: menu de consola para consultar el clima actual y el pronóstico de 7 días con OpenMeteo."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

DATA_DIR = Path.home() / ".weather"
DATA_FILE = DATA_DIR / "cities.json"
HTTP_TIMEOUT_SECONDS = 10
MENU_BAR = "═" * 40
FORECAST_DAYS = 7

# Códigos WMO que OpenMeteo reporta en ``daily.weather_code``, traducidos
# a descripciones cortas en español.
_WMO_DESCRIPTIONS: dict[int, str] = {
    0: "Despejado",
    1: "Mayormente despejado",
    2: "Parcialmente nublado",
    3: "Nublado",
    45: "Niebla",
    48: "Niebla con escarcha",
    51: "Llovizna leve",
    53: "Llovizna moderada",
    55: "Llovizna intensa",
    56: "Llovizna helada leve",
    57: "Llovizna helada intensa",
    61: "Lluvia leve",
    63: "Lluvia moderada",
    65: "Lluvia fuerte",
    66: "Lluvia helada leve",
    67: "Lluvia helada fuerte",
    71: "Nieve leve",
    73: "Nieve moderada",
    75: "Nieve intensa",
    77: "Granos de nieve",
    80: "Chubascos leves",
    81: "Chubascos moderados",
    82: "Chubascos violentos",
    85: "Chubascos de nieve leves",
    86: "Chubascos de nieve intensos",
    95: "Tormenta eléctrica",
    96: "Tormenta con granizo leve",
    99: "Tormenta con granizo fuerte",
}

# Abreviaturas de días y meses en español para formatear las fechas del
# pronóstico sin depender del locale de la consola.
_WEEKDAYS_ES = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
_MONTHS_ES = [
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic",
]

# Códigos ANSI: cyan (menú), amarillo (temperatura), verde/rojo (ok/error).
_CYAN = "96"
_YELLOW = "93"
_GREEN = "92"
_RED = "91"

# En tuberías o redirecciones el color se degrada a texto plano.
_IS_TTY = sys.stdout.isatty()


def _paint(text: str, code: str) -> str:
    """Devuelve ``text`` envuelto en el color ANSI ``code`` si hay terminal."""
    if _IS_TTY:
        return f"\x1b[{code}m{text}\x1b[0m"
    return text


# ---------------------------------------------------------------------------
# Persistencia
# ---------------------------------------------------------------------------


def _load_data() -> dict[str, Any]:
    """Carga ciudades, ciudad default y unidad desde el archivo JSON.

    Returns:
        Estado con las claves ``unit`` (``"C"`` o ``"F"``), ``default``
        (nombre de la ciudad default o ``None``) y ``cities`` (lista de
        dicts con name, country, latitude y longitude).
    """
    if not DATA_FILE.exists():
        return {"unit": "C", "default": None, "cities": []}
    try:
        with DATA_FILE.open(encoding="utf-8") as fh:
            data = json.load(fh)
    except json.JSONDecodeError:
        return {"unit": "C", "default": None, "cities": []}
    data.setdefault("unit", "C")
    data.setdefault("default", None)
    data.setdefault("cities", [])
    return data


def _save_data(data: dict[str, Any]) -> None:
    """Guarda el estado de la aplicacion en el archivo JSON."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with DATA_FILE.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# APIs OpenMeteo
# ---------------------------------------------------------------------------


def _get_json(url: str) -> dict[str, Any]:
    """Ejecuta un GET y decodifica la respuesta JSON.

    Args:
        url: URL completa con query string.

    Returns:
        Respuesta decodificada como diccionario.

    Raises:
        urllib.error.URLError: Error de conexion, DNS o HTTP invalido.
        TimeoutError: La respuesta excedio ``HTTP_TIMEOUT_SECONDS``.
    """
    with urllib.request.urlopen(url, timeout=HTTP_TIMEOUT_SECONDS) as response:
        return json.load(response)


def _geocode_city(name: str) -> dict[str, Any] | None:
    """Busca una ciudad en la API de geocoding de OpenMeteo.

    Args:
        name: Nombre de la ciudad a buscar.

    Returns:
        Dict con ``name``, ``country``, ``latitude`` y ``longitude``,
        o ``None`` si la busqueda no arrojo resultados.
    """
    query = urllib.parse.urlencode(
        {"name": name, "count": 1, "language": "es", "format": "json"}
    )
    payload = _get_json(f"{GEOCODING_URL}?{query}")
    results = payload.get("results") or []
    if not results:
        return None
    top = results[0]
    return {
        "name": top["name"],
        "country": top.get("country", ""),
        "latitude": top["latitude"],
        "longitude": top["longitude"],
    }


def _fetch_temperature(city: dict[str, Any], unit: str) -> float | None:
    """Consulta la temperatura actual de una ciudad via OpenMeteo.

    Args:
        city: Dict con ``latitude`` y ``longitude`` de la ciudad.
        unit: ``"C"`` para Celsius (default de la API) o ``"F"`` para
            Fahrenheit.

    Returns:
        Temperatura actual en la unidad pedida, o ``None`` si la API no
        reporta el campo ``temperature_2m``.
    """
    params: dict[str, Any] = {
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "current": "temperature_2m",
    }
    if unit == "F":
        params["temperature_unit"] = "fahrenheit"
    query = urllib.parse.urlencode(params)
    payload = _get_json(f"{FORECAST_URL}?{query}")
    current = payload.get("current") or {}
    return current.get("temperature_2m")


def _fetch_daily_forecast(
    city: dict[str, Any], unit: str
) -> dict[str, list[Any]] | None:
    """Consulta el pronóstico diario de 7 días de una ciudad via OpenMeteo.

    Args:
        city: Dict con ``latitude`` y ``longitude`` de la ciudad.
        unit: ``"C"`` para Celsius (default de la API) o ``"F"`` para
            Fahrenheit.

    Returns:
        Bloque ``daily`` de la respuesta con las listas ``time``,
        ``temperature_2m_max``, ``temperature_2m_min`` y ``weather_code``,
        o ``None`` si la API no reporta el bloque diario.
    """
    params: dict[str, Any] = {
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "daily": "temperature_2m_max,temperature_2m_min,weather_code",
        "forecast_days": FORECAST_DAYS,
        "timezone": "auto",
    }
    if unit == "F":
        params["temperature_unit"] = "fahrenheit"
    query = urllib.parse.urlencode(params)
    payload = _get_json(f"{FORECAST_URL}?{query}")
    daily = payload.get("daily") or {}
    if not daily.get("time"):
        return None
    return daily


def _wmo_description(code: Any) -> str:
    """Convierte un código WMO de OpenMeteo en una descripción corta."""
    return _WMO_DESCRIPTIONS.get(code, "Tiempo desconocido")


def _format_day(iso_date: str) -> str:
    """Da formato ``"mié 03 dic"`` a una fecha ISO del pronóstico."""
    try:
        day = date.fromisoformat(iso_date)
    except ValueError:
        return iso_date
    return f"{_WEEKDAYS_ES[day.weekday()]} {day.day:02d} {_MONTHS_ES[day.month - 1]}"


def _unit_symbol(unit: str) -> str:
    """Convierte ``"C"``/``"F"`` en el simbolo ``°C``/``°F``."""
    return "°F" if unit == "F" else "°C"


# ---------------------------------------------------------------------------
# Mensajes y acciones del menu
# ---------------------------------------------------------------------------


def _render_menu(city_count: int, unit: str) -> None:
    """Imprime el menu principal con el estado actual."""
    print(_paint(MENU_BAR, _CYAN))
    print(_paint("         WEATHER CLI", _CYAN))
    print(_paint(MENU_BAR, _CYAN))
    print("  1. Clima de ciudad default")
    print(f"  2. Clima de todas las ciudades ({city_count})")
    print("  3. Buscar y agregar ciudad")
    print("  4. Eliminar ciudad")
    print("  5. Establecer ciudad default")
    print(f"  6. Pronóstico 7 días de todas las ciudades ({city_count})")
    print(f"  8. Ajustes ({_unit_symbol(unit)})")
    print("  9. Salir")
    print(_paint(MENU_BAR, _CYAN))


def _show_weather(data: dict[str, Any], city: dict[str, Any]) -> None:
    """Imprime la temperatura actual de una ciudad, con mensaje si falla."""
    label = city["name"]
    if city.get("country"):
        label = f"{city['name']}, {city['country']}"
    try:
        temperature = _fetch_temperature(city, data["unit"])
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        print(f"  {_paint('✗', _RED)} No se pudo consultar {label}: {exc.reason if hasattr(exc, 'reason') else exc}")
        return
    if temperature is None:
        print(f"  {_paint('✗', _RED)} OpenMeteo no reporta temperatura para {label}.")
        return
    reading = f"{temperature}{_unit_symbol(data['unit'])}"
    print(f"  {_paint('✓', _GREEN)} {label}: {_paint(reading, _YELLOW)}")


def _show_forecast(data: dict[str, Any], city: dict[str, Any]) -> None:
    """Imprime el pronóstico de 7 días de una ciudad, con mensaje si falla.

    Un fallo de red o una respuesta incompleta no abortan al resto de
    ciudades: cada bloque es independiente, como en la opción 2.
    """
    label = city["name"]
    if city.get("country"):
        label = f"{city['name']}, {city['country']}"
    try:
        daily = _fetch_daily_forecast(city, data["unit"])
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        print(f"  {_paint('✗', _RED)} No se pudo consultar {label}: {exc.reason if hasattr(exc, 'reason') else exc}")
        return
    if daily is None:
        print(f"  {_paint('✗', _RED)} OpenMeteo no reporta pronóstico para {label}.")
        return
    times = daily.get("time") or []
    max_temps = daily.get("temperature_2m_max") or []
    min_temps = daily.get("temperature_2m_min") or []
    codes = daily.get("weather_code") or []
    unit_sym = _unit_symbol(data["unit"])
    print(f"  {_paint('✓', _GREEN)} Pronóstico para {label}:")
    for iso_date, tmax, tmin, code in zip(times, max_temps, min_temps, codes):
        tmax_text = f"{tmax:g}{unit_sym}" if tmax is not None else "—"
        tmin_text = f"{tmin:g}" if tmin is not None else "—"
        print(f"    {_format_day(iso_date)}  {tmin_text} / {tmax_text}  {_wmo_description(code)}")


def _pick_city(data: dict[str, Any], action: str) -> dict[str, Any] | None:
    """Muestra la lista numerada de ciudades y pide elegir una.

    Args:
        data: Estado actual de la aplicacion.
        action: Verbo a mostrar en el prompt (ej. ``"eliminar"``).

    Returns:
        La ciudad elegida como dict, o ``None`` si no hay ciudades o
        el numero no es valido.
    """
    cities = data["cities"]
    if not cities:
        print(f"  {_paint('✗', _RED)} No hay ciudades guardadas. Agrega una con la opción 3.")
        return None
    for index, city in enumerate(cities, start=1):
        default_tag = " (default)" if city["name"] == data["default"] else ""
        print(f"  {index}. {city['name']}, {city['country']}{default_tag}")
    choice = input(f"  ¿Qué ciudad quieres {action}? ").strip()
    try:
        position = int(choice)
    except ValueError:
        print(f"  {_paint('✗', _RED)} '{choice}' no es un número.")
        return None
    if not 1 <= position <= len(cities):
        print(f"  {_paint('✗', _RED)} Número fuera de rango.")
        return None
    return cities[position - 1]


def _add_city(data: dict[str, Any]) -> None:
    """Opción 3: buscar una ciudad por nombre y agregarla al registro."""
    name = input("  Nombre de la ciudad: ").strip()
    if not name:
        print(f"  {_paint('✗', _RED)} Escribe un nombre para buscar.")
        return
    try:
        city = _geocode_city(name)
    except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
        print(f"  {_paint('✗', _RED)} Error de conexión con OpenMeteo: {exc}")
        return
    if city is None:
        print(f"  {_paint('✗', _RED)} No se encontró ninguna ciudad llamada '{name}'.")
        return
    if any(c["name"] == city["name"] for c in data["cities"]):
        print(f"  • '{city['name']}' ya está en tu lista.")
        return
    data["cities"].append(city)
    if data["default"] is None:
        data["default"] = city["name"]
        print(f"  {_paint('✓', _GREEN)} {city['name']}, {city['country']} agregada y establecida como default.")
    else:
        print(f"  {_paint('✓', _GREEN)} {city['name']}, {city['country']} agregada.")
    _save_data(data)


def _remove_city(data: dict[str, Any]) -> None:
    """Opción 4: eliminar una ciudad del registro."""
    city = _pick_city(data, "eliminar")
    if city is None:
        return
    data["cities"].remove(city)
    if data["default"] == city["name"]:
        data["default"] = None
        print(f"  {_paint('✓', _GREEN)} {city['name']} eliminada. Ya no hay ciudad default.")
    else:
        print(f"  {_paint('✓', _GREEN)} {city['name']} eliminada.")
    _save_data(data)


def _set_default_city(data: dict[str, Any]) -> None:
    """Opción 5: elegir cual ciudad guardada sera la default."""
    city = _pick_city(data, "establecer como default")
    if city is None:
        return
    data["default"] = city["name"]
    print(f"  {_paint('✓', _GREEN)} Ciudad default: {city['name']}.")
    _save_data(data)


def _open_settings(data: dict[str, Any]) -> None:
    """Opción 8: mostrar y (opcionalmente) invertir la unidad de grados."""
    current = _unit_symbol(data["unit"])
    other = "°F" if data["unit"] == "C" else "°C"
    answer = input(f"  Unidad actual: {current}. ¿Cambiar a {other}? (s/n) ").strip().lower()
    if answer == "s":
        data["unit"] = "F" if data["unit"] == "C" else "C"
        print(f"  {_paint('✓', _GREEN)} Unidad cambiada a {other}.")
        _save_data(data)
    else:
        print("  • Unidad sin cambios.")


def main() -> None:
    """Ejecuta el bucle principal del menu de Weather CLI."""
    # La consola de Windows puede usar cp1252, incapaz de imprimir ═, ° o ✓.
    sys.stdout.reconfigure(encoding="utf-8")
    # La consola clásica de Windows trae el procesamiento ANSI desactivado;
    # esta llamada lo activa. En otros sistemas es un no-op.
    os.system("")
    data = _load_data()
    while True:
        _render_menu(len(data["cities"]), data["unit"])
        option = input("  Selecciona una opción: ").strip()
        if option == "1":
            if data["default"] is None:
                print(f"  {_paint('✗', _RED)} No hay ciudad default. Agrega una con la opción 3.")
            else:
                default_city = next(
                    (c for c in data["cities"] if c["name"] == data["default"]), None
                )
                if default_city is None:
                    print(f"  {_paint('✗', _RED)} La ciudad default no está en la lista. Usa la opción 5.")
                else:
                    _show_weather(data, default_city)
        elif option == "2":
            if not data["cities"]:
                print(f"  {_paint('✗', _RED)} No hay ciudades guardadas. Agrega una con la opción 3.")
            else:
                for city in data["cities"]:
                    _show_weather(data, city)
        elif option == "3":
            _add_city(data)
        elif option == "4":
            _remove_city(data)
        elif option == "5":
            _set_default_city(data)
        elif option == "6":
            if not data["cities"]:
                print(f"  {_paint('✗', _RED)} No hay ciudades guardadas. Agrega una con la opción 3.")
            else:
                for city in data["cities"]:
                    _show_forecast(data, city)
        elif option == "8":
            _open_settings(data)
        elif option == "9":
            print("  ¡Hasta luego!")
            break
        else:
            print(f"  {_paint('✗', _RED)} '{option}' no es una opción válida.")


if __name__ == "__main__":
    main()
