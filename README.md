# Community Health AI

A research and engineering prototype for multilingual, multimodal injury intake,
triage support, and healthcare navigation in Nigeria. It is designed for synthetic
patient data and is not for clinical use.

## Requirements

- macOS or Linux with Python 3.11 available through uv
- uv 0.14 or later

For the current workspace, uv is installed in the ignored `.tools/uv` directory.
Commands below use that project-local copy. If it is missing, bootstrap it into the
project without a system-wide install:

```sh
python3 -m pip install --target .tools/uv uv
```

## Install

From the repository root:

```sh
UV_CACHE_DIR=.tools/cache UV_PYTHON_INSTALL_DIR=.tools/python \
  PYTHONPATH=.tools/uv python3 -m uv sync --python 3.11
```

uv uses the `.python-version` pin and creates or updates `.venv`. Copy
`.env.example` to `.env` and adjust local settings if needed. The API can run
without a database connection; database access is opened only when a service
requests a session.

## Run the API

```sh
.venv/bin/python -m uvicorn app.main:app --app-dir backend --reload
```

The development server listens on `http://127.0.0.1:8000` by default. Useful
endpoints:

- `GET /health`
- `GET /api/v1/status`
- Interactive API schema at `/docs`

## Test and lint

```sh
.venv/bin/python -m pytest
.venv/bin/ruff check .
```

## Current scope

Stage 1 provides the backend shell, environment settings, lazy PostgreSQL session
configuration, and API status endpoints. It does not perform clinical assessment,
dispatch emergencies, contact hospitals, process real patient data, or load AI
models. All downstream clinical workflows remain research prototypes requiring
professional oversight.

See [docs/architecture.md](docs/architecture.md) for the approved architecture,
model plan, service boundaries, data flow, and staged implementation plan.
