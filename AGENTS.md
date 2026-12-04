# AGENTS.md

## Stack reality check (read first)

- The executable source of truth is `pyproject.toml`: this is a **Python 3.12** package managed by **uv** (`uv_build`, src layout).
- `Readme.md` has a "Stack: Bun.js" line and a `bun init` instruction — that is stale/planning text, not what is wired up. Do **not** scaffold in TypeScript/Bun; there is no `package.json`, no lockfile, nothing JS. Work in Python.

## What this is

A menu-driven CLI weather app, implemented in a single file (`src/weather/__init__.py`). It resolves a city via the OpenMeteo Geocoding API (`https://geocoding-api.open-meteo.com/v1/search?name=...&count=1&language=es&format=json`) and fetches current temperature via `https://api.open-meteo.com/v1/forecast` (`current=temperature_2m`, `temperature_unit=fahrenheit` for °F). HTTP is stdlib `urllib` only — zero runtime dependencies by decision. State (cities, default city, °C/°F unit) persists in `~/.weather/cities.json`, not in the repo.

## Commands

- **Test gate (mandatory):** run `uv run pytest -q` before `uv run weather` or any build step. Never ship/run when tests fail.
- Run the CLI entrypoint: `uv run weather` (console script defined in `pyproject.toml` as `weather = "weather:main"`, pointing at `src/weather/__init__.py::main`).
- Add dependencies with `uv add <pkg>` — there is **no committed lockfile**; use `uv.lock` as the lock artifact and commit it once it exists.
- First `uv run` may create `.venv/` (gitignored).
- **Do not remove** the `sys.stdout.reconfigure(encoding="utf-8")` line in `main()`: the Windows console may default to cp1252, which cannot encode `═`, `°` or `✓` and crashes with `UnicodeEncodeError`.

## Not present (do not assume)

- No tests, no lint/format/typecheck config, no CI workflows. Nothing to run beyond the entrypoint itself; adding a test runner means choosing and wiring one.
- `.atl/` is tooling cache, not project content — leave it alone.
- Only committed files: `.gitignore`, `.python-version`, `Readme.md`, `pyproject.toml`, `src/weather/__init__.py`. README is in Spanish; the plan it describes is real product intent even though its stack section is stale.
