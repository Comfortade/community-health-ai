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

The development server listens on `http://127.0.0.1:8000` by default. To use the
approved local verification port, pass `--host 127.0.0.1 --port 8765`. Useful
endpoints:

- `GET /health`
- `GET /api/v1/status`
- `POST /api/v1/patients`
- `POST /api/v1/cases`
- `GET /api/v1/cases/{case_id}`
- `POST /api/v1/cases/{case_id}/evidence`
- `GET /api/v1/cases/{case_id}/evidence`
- `GET /api/v1/cases/{case_id}/events`
- `POST /api/v1/cases/{case_id}/process`
- `POST /api/v1/cases/{case_id}/clarifications`
- `GET /api/v1/cases/{case_id}/assessment`
- `GET /api/v1/cases/{case_id}/status`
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

Local model smoke tests are opt-in and require the MLX extra plus Metal access.
For the cached MedGemma conversion:

```sh
CHAI_MEDGEMMA_MLX_PATH=.tools/hf-cache/models--mlx-community--medgemma-1.5-4b-it-4bit/snapshots/762746b7a72b0b68dd8fa3f9aea5dc3980674d23 \
  .venv/bin/python -m pytest -m local_model tests/test_local_model_smoke.py -k medgemma
```

This optional check uses a generated synthetic image. It is not part of default
tests or a clinical evaluation.

## Multimodal and workflow services

The provider layer defines validated speech, language, vision and embedding
contracts, test doubles, lazy model loading, serialized inference, timeouts and
local MLX adapters for the approved model IDs. Model files live only in the
ignored `.tools/hf-cache`; adapters require local paths and do not download files
implicitly. See [docs/models.md](docs/models.md) for pinned revisions, licenses,
artifact checks and cache locations. This execution environment did not expose a
Metal device, so real local inference has not been verified. After the user
completed the gated terms, the pinned 4-bit MLX MedGemma conversion was downloaded
to the ignored project cache and verified; its original BF16 shards were not
downloaded.

Structured evidence fusion preserves source observations, provenance and
limitations, flags duplicates and conflicts, and distinguishes unknown,
unavailable, negative and positive evidence. Hybrid retrieval combines keyword
ranking with optional vector search and records section-level references. The
LangGraph workflow validates and fuses evidence, requests bounded clarification,
resumes by case ID, retrieves approved content and flags professional review.
Urgency remains `unassessed`; retrieval has no authoritative corpus yet, and
vector retrieval is inactive until an embedding model is selected.

## Current scope

Stages 1–5 provide the backend foundation and synthetic intake, provider-neutral
multimodal adapters, evidence fusion, hybrid retrieval, pgvector schema support,
and resumable review-oriented workflow endpoints. The workflow does not perform
autonomous clinical triage; urgency stays unassessed. No real retrieval corpus,
facility directory, frontend, dispatch, hospital contact or external notification
is implemented. Use synthetic patient information only. All later clinical
workflows remain research prototypes requiring professional oversight.

## Development recovery

Read [AGENTS.md](AGENTS.md), [docs/implementation_plan.md](docs/implementation_plan.md),
and [docs/progress.md](docs/progress.md) before resuming work. Inspect Git history
and working-tree changes, verify the recorded state, then continue at the first
incomplete acceptance criterion. Preserve `.tools/` caches and uncommitted work.

See [docs/architecture.md](docs/architecture.md) for the approved architecture,
model plan, service boundaries, data flow, and staged implementation plan.
