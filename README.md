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

Apply the database schema after configuring a local PostgreSQL database:

```sh
.venv/bin/alembic upgrade head
```

## Run the API

```sh
.venv/bin/python -m uvicorn app.main:app --app-dir backend --reload
```

The development server listens on `http://127.0.0.1:8000` by default. Useful
endpoints:

- `GET /health`
- `GET /api/v1/status`
- `POST /api/v1/patients`
- `POST /api/v1/cases`
- `GET /api/v1/cases/{case_id}`
- `POST /api/v1/cases/{case_id}/evidence`
- `GET /api/v1/cases/{case_id}/evidence`
- `GET /api/v1/cases/{case_id}/events`
- Interactive API schema at `/docs`

Patient and case creation accept JSON. Evidence creation accepts multipart form
data: use `modality=text` with a `content` field, or `modality=audio`/`image` with
one `upload` file. Supported audio containers are WAV, MP3, FLAC and Ogg; supported
images are JPEG, PNG and WebP. Upload bytes are bounded by `MAX_UPLOAD_BYTES`
(10 MiB by default), file content is checked against its extension, and images are
re-encoded without carrying metadata. Files stay under the ignored private
`UPLOAD_STORAGE_DIR` (default `data/uploads`) with generated names and restrictive
local permissions.

## Test and lint

```sh
.venv/bin/python -m pytest
.venv/bin/ruff check .
```

The portable suite uses in-memory SQLite. A separate PostgreSQL integration check
compiles schema DDL and optionally checks a live service when `TEST_DATABASE_URL`
is set. It does not create or alter database tables.

## Current scope

Stages 1 and 2 provide the backend shell, environment settings, PostgreSQL session
configuration and initial Alembic schema; synthetic patient/case/evidence records;
and local private audio/image storage. No inference, clinical assessment,
dispatch, hospital contact, real notification, or frontend is implemented. Do not
use real patient information. All later clinical workflows remain research
prototypes requiring professional oversight.

See [docs/architecture.md](docs/architecture.md) for the approved architecture,
model plan, service boundaries, data flow, and staged implementation plan.
