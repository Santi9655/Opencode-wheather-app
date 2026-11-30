# AGENTS.md

## Stack reality check (read first)

- The executable source of truth is `pyproject.toml`: this is a **Python 3.12** package managed by **uv** (`uv_build`, src layout).
- `Readme.md` has a "Stack: Bun.js" line and a `bun init` instruction — that is stale/planning text, not what is wired up. Do **not** scaffold in TypeScript/Bun; there is no `package.json`, no lockfile, nothing JS. Work in Python.

## What this is

A CLI weather app scaffold. `src/weather/__init__.py` only contains a hello-world `main()`. Target features per `Readme.md`: menu-driven console app that resolves a city via the OpenMeteo Geocoding API (`https://geocoding-api.open-meteo.com/v1/search`) and fetches weather via `https://api.open-meteo.com/v1/forecast`; saved/default cities and temperature units are meant to persist between runs.

## Commands

- Run the CLI entrypoint: `uv run weather` (console script defined in `pyproject.toml` as `weather = "weather:main"`, pointing at `src/weather/__init__.py::main`).
- Add dependencies with `uv add <pkg>` — there is **no committed lockfile**; use `uv.lock` as the lock artifact and commit it once it exists.
- First `uv run` may create `.venv/` (gitignored).

## Not present (do not assume)

- No tests, no lint/format/typecheck config, no CI workflows. Nothing to run beyond the entrypoint itself; adding a test runner means choosing and wiring one.
- `.atl/` is tooling cache, not project content — leave it alone.
- Only committed files: `.gitignore`, `.python-version`, `Readme.md`, `pyproject.toml`, `src/weather/__init__.py`. README is in Spanish; the plan it describes is real product intent even though its stack section is stale.
