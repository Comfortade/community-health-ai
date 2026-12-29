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

Start the pinned ARM64 PostgreSQL 17/PostGIS/pgvector development service. It
binds only to loopback and stores data in a Docker named volume:

```sh
docker compose up -d db
```

The `.env.example` database password is a local development placeholder only.
Apply the database schema:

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

Node.js 26.15.1 and npm 11.21.3 were installed with Homebrew after user approval.
From `frontend`, install the locked dependencies and run the local UI:

```sh
npm ci
npm run dev
```

The Vite app binds to `http://127.0.0.1:5173` and calls the API at
`http://127.0.0.1:8765` by default. `VITE_API_URL` can override the local API
address. Validate the production bundle with `npm run build`. Never expose the
development server publicly.

Patient access starts at an account-free welcome screen. The backend issues a
revocable, expiring HttpOnly guest-session cookie and restores the current
patient and most recent case after a browser reload. The frontend never asks
patients for or stores a patient token. Professional demo login remains separate
and facility scoped. Normal API inference uses `INFERENCE_MODE=local` and the
approved cached models. If models or Metal are unavailable, processing returns
an error; it never silently uses mocks. `INFERENCE_MODE=mock` is for
deterministic tests and is shown in the portal banner.

For repeatable end-to-end tests, keep the API and Vite running on those loopback
ports, seed the fictional facilities, then run:

```sh
.venv/bin/python scripts/seed_demo_facilities.py
cd frontend
npm run test:e2e
```

The Playwright suite uses installed Google Chrome (`channel: "chrome"`) at
desktop (1365×900) and mobile (390×844) viewports. It generates synthetic WAV
and PNG inputs, drives patient/clinician/facility portals through review,
referral and journey events, checks SSE updates and role boundaries, and saves
screenshots and traces under ignored `frontend/test-results/`. No Playwright
browser download is needed when Google Chrome is installed. GitHub Actions runs
the journey on macOS with installed Chrome and an isolated SQLite test database.

For a clean local SQLite browser database, stop any API on port 8765, then run
this in one shell:

```sh
mkdir -p .tools
PYTHONPATH=backend DATABASE_URL=sqlite+pysqlite:///./.tools/browser-e2e.sqlite \
  .venv/bin/python scripts/init_browser_test_db.py
PYTHONPATH=backend DATABASE_URL=sqlite+pysqlite:///./.tools/browser-e2e.sqlite \
  .venv/bin/python scripts/seed_demo_facilities.py
PYTHONPATH=backend DATABASE_URL=sqlite+pysqlite:///./.tools/browser-e2e.sqlite \
  UPLOAD_STORAGE_DIR=.tools/browser-e2e-uploads \
  .venv/bin/python -m uvicorn app.main:app --app-dir backend \
  --host 127.0.0.1 --port 8765
```

Run `npm run dev -- --host 127.0.0.1 --port 5173` in `frontend` in a second
shell, then `npm run test:e2e`. Professional demo credentials are local synthetic
placeholders; patients use guest access.

## Stage 7: urgency and facility matching foundation

Clinical urgency is represented separately from suspected injury categories:
`unassessed`, `immediate`, `urgent`, `lower_assessed_urgency`, and `uncertain`.
No clinical rules are configured. Only an explicitly synthetic fixture or a
clinician review may assign an assessed value; assignment records a versioned
protocol trace and requires an override reason when changing an existing value.

Facility matching uses source-labelled records and PostGIS radius search. The
idempotent importer accepts a user-provided CSV plus explicit column mappings.
[GRID3 Nigeria Health Facilities v4.0](https://data.grid3.org/datasets/GRID3::grid3-nga-health-facilities-v4-0)
is listed under CC BY 4.0 and covers all 36 states and the FCT. The local import
contains 58,529 records with usable location data; 11,706 source records without
usable coordinates or IDs are not spatially indexed. GRID3 v3.0 remains preserved
as a fallback, while matching prefers v4. Neither version establishes current
facility operation, capabilities or availability. Fictional Lagos facilities
remain for synthetic demonstrations. See
[facility data provenance](docs/facility_data.md).
OSRM routing refuses locations unless explicitly synthetic; automated tests use
a mock router. Real patient coordinates are not sent to external routing.

To resume or start the official v3.0 fallback download, run
`.venv/bin/python scripts/download_grid3_ranges.py`. It preserves the existing
partial file, requests verified byte ranges from the HDX resource in parallel,
and keeps completed data and temporary ranges below ignored `.tools/`. To fetch
and import the current v4 release, run
`.venv/bin/python scripts/download_grid3_v4.py`, followed by
`PYTHONPATH=backend .venv/bin/python scripts/import_grid3_v4.py` with the local
database configured. The v4 fetcher validates item ID, layer fields, national
coverage, count and checksum, and resumes verified feature pages. To import v3
into the local database after migrations, run
`.venv/bin/python scripts/import_grid3_facilities.py` with the configured
`DATABASE_URL` and `PYTHONPATH=backend`.

## Stage 8: simulated referral and notifications

Run `scripts/seed_demo_facilities.py` after database migrations to add fictional
facilities. Local professional demo bearer credentials are configurable with
`DEMO_PROFESSIONAL_ACCOUNTS` in `.env`; the example
values are public demo placeholders and must not be used as production secrets.
The clinician reviewer token is `REMOVED_STATIC_DEMO_CREDENTIAL`, and the first facility token is
`REMOVED_STATIC_DEMO_CREDENTIAL`.

Consent is required before sharing case details or a location. PostGIS matching
uses only an explicitly consented coordinate. OSRM receives only coordinates
marked synthetic; actual coordinates do not go to external routing. The
API exposes `POST /api/v1/facilities/search`, consent create/revoke, referral
create/read/accept/decline/cancel, patient journey updates, clinician review,
facility referral inbox, professional case detail, and scoped notification
list/SSE endpoints. Referral and journey state are separate. All notification
records are simulated. A clinician-confirmed `immediate` or `urgent` case can
produce locally persisted simulated alerts to matched facility records after
case-detail and location consent. These alerts are not sent to GRID3
facilities or any external person. The alert tells recipients that it is a
simulation and patients should not wait for digital acceptance.

Use guest access for patient intake and referral actions, the clinician review
token for urgency confirmation, and a facility token only for that facility’s
pending cases and milestones. SSE clients send `Last-Event-ID` to resume from a
prior integer event sequence. Professional credentials remain local demo
credentials, not production identity. There is no real hospital dispatch or
external notification provider.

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

The portable suite uses in-memory SQLite. With Compose running, the PostgreSQL
integration suite verifies live extensions, spatial/vector queries and checkpoint
recovery using synthetic rows:

```sh
TEST_DATABASE_URL='postgresql+psycopg://community_health_ai@127.0.0.1:5432/community_health_ai' \
  .venv/bin/python -m pytest -q tests/integration
```

Local model smoke tests are opt-in and run one checkpoint per process. The four
approved MLX model checks require the MLX extra and host Metal access. E5 uses
local PyTorch MPS when available and CPU otherwise.
For the cached MedGemma conversion:

```sh
CHAI_MEDGEMMA_MLX_PATH=.tools/hf-cache/models--mlx-community--medgemma-1.5-4b-it-4bit/snapshots/762746b7a72b0b68dd8fa3f9aea5dc3980674d23 \
  .venv/bin/python -m pytest -m local_model tests/test_local_model_smoke.py -k medgemma
```

This optional check uses a generated synthetic image. It is not part of default
tests or a clinical evaluation.

The approved multilingual E5-small snapshot is pinned to revision
`614241f622f53c4eeff9890bdc4f31cfecc418b3` in `.tools/hf-cache`. To verify local
embedding and synthetic retrieval on Apple Silicon:

```sh
CHAI_E5_MODEL_PATH=.tools/hf-cache/models--intfloat--multilingual-e5-small/snapshots/614241f622f53c4eeff9890bdc4f31cfecc418b3 \
  .venv/bin/python -m pytest -s -q tests/test_local_model_smoke.py -k native_multilingual_e5_small
```

## Multimodal and workflow services

The provider layer defines validated speech, language, vision and embedding
contracts, test doubles, lazy model loading, serialized inference, timeouts and
local MLX adapters for the approved model IDs. E5 query/passages use task
prefixes, attention-mask mean pooling, 384 dimensions and L2 normalization.
Model files live only in the
ignored `.tools/hf-cache`; adapters require local paths and do not download files
implicitly. See [docs/models.md](docs/models.md) for pinned revisions, licenses,
artifact checks and cache locations. Native inference for the four approved
models and local E5-on-MPS embeddings passed synthetic smoke checks outside the
managed sandbox. After the user completed the gated terms, the pinned 4-bit MLX
MedGemma conversion was downloaded to the ignored project cache and verified;
its original BF16 shards were not downloaded.

Structured evidence fusion preserves source observations, provenance and
limitations, flags duplicates and conflicts, and distinguishes unknown,
unavailable, negative and positive evidence. Hybrid retrieval combines keyword
ranking with optional vector search and records section-level references. The
LangGraph workflow validates and fuses evidence, requests bounded clarification,
resumes by case ID, retrieves approved content and flags professional review.
Urgency remains `unassessed`; retrieval has no authoritative corpus yet. Local
embedding inference and pgvector persistence are verified with synthetic text.

## Native Apple Silicon inference

Native inference runs on the macOS host with Apple Silicon and Metal. The
PostgreSQL Compose service is Linux ARM64 and has no Metal access; do not run
these models inside that container. Models are cached locally and loaded one at
a time. For the verified full synthetic audio/text/image workflow (which uses
`say` and `afconvert` to generate speech and a generated geometric image):

```sh
CHAI_WHISPER_EN_MLX_PATH=.tools/native-mlx/english-whisper \
  .venv/bin/python scripts/native_multimodal_workflow.py
```

It uses actual Whisper Small, Qwen3.5-2B and MedGemma 1.5 4B inference, records
model latency and process peak RSS, unloads models sequentially, fuses evidence
and resumes the review workflow. The measured process peak is cumulative across
sequential model loads, not an isolated per-model maximum. These are engineering
smoke checks, not medical validation. Mocked API/browser workflows are separate
and do not run these models.

## Current scope and limitations

Stages 1–11 implement guest sessions requiring a name and age choice,
patient-focused multimodal intake,
local-first approved-model inference, consented location selection, imported
GRID3 v4 facilities, clinician review and simulated referral updates. The
complete mock browser journey passed in desktop/mobile Chrome; native checks
and a separate actual-model multimodal run are documented in
`docs/implementation_report.md`. The PostGIS database contains GRID3 v4 records
with v3 preserved as fallback. Patients can choose “Prefer not to answer” for
age. Adult choices are 18–29, 30–39, 40–49, 50–59, and 60–69, with a separate
70-or-older option. The map’s external tiles may be unavailable
offline. Pidgin copy still needs native-speaker review, and Safari/iOS recording
and camera flows still need manual verification. Urgency remains unassessed
unless a clinician assigns it in the synthetic demo. No real hospital contact,
emergency dispatch, paid API or public deployment is included. Use synthetic
patient information.

## Development recovery

Read [AGENTS.md](AGENTS.md), [docs/implementation_plan.md](docs/implementation_plan.md),
and [docs/progress.md](docs/progress.md) before resuming work. Inspect Git history
and working-tree changes, verify the recorded state, then continue at the first
incomplete acceptance criterion. Preserve `.tools/` caches and uncommitted work.

See [docs/architecture.md](docs/architecture.md) for the approved architecture,
model plan, service boundaries, data flow, and staged implementation plan.
