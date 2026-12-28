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

## Stage 7: urgency and facility matching foundation

Clinical urgency is represented separately from suspected injury categories:
`unassessed`, `immediate`, `urgent`, `lower_assessed_urgency`, and `uncertain`.
No clinical rules are configured. Only an explicitly synthetic fixture or a
clinician review may assign an assessed value; assignment records a versioned
protocol trace and requires an override reason when changing an existing value.

Facility matching uses source-labelled records and PostGIS radius search. The
idempotent importer accepts a user-provided CSV plus explicit column mappings.
For Nigeria Health Facility Registry data, obtain permitted access and an export
from the [official registry](https://hfr.fmohconnect.gov.ng/) first; do not bypass access controls. Use the
fictional seed facilities with `.venv/bin/python scripts/seed_demo_facilities.py`
until permitted data is available. Unknown capability and availability remain
unknown. Seeded capacity is simulated. OSRM routing refuses locations unless
the caller explicitly labels them synthetic; automated tests use a mock router.
Real patient coordinates are not sent to external routing.

## Stage 8: simulated referral and notifications

Run `scripts/seed_demo_facilities.py` after database migrations to add fictional
facilities. Local demo bearer credentials are configurable with
`DEMO_PATIENT_TOKEN` and `DEMO_PROFESSIONAL_ACCOUNTS` in `.env`; the example
values are public demo placeholders and must not be used as production secrets.
The default patient token is `REMOVED_STATIC_DEMO_CREDENTIAL`, the clinician reviewer
token is `REMOVED_STATIC_DEMO_CREDENTIAL`, and the first facility token is
`REMOVED_STATIC_DEMO_CREDENTIAL`.

Consent is required before sharing case details or a synthetic location. The
API exposes `POST /api/v1/facilities/search`, consent create/revoke, referral
create/read/accept/decline/cancel, patient journey updates, clinician review,
facility referral inbox, professional case detail, and scoped notification
list/SSE endpoints. Referral and journey state are separate. All notification
records are simulated. A clinician-confirmed `immediate` or `urgent` case can
produce alerts only to nearby fictional facilities after case-detail and
synthetic-location consent. The alert tells recipients that it is a simulation
and patients should not wait for digital acceptance.

Use the patient token for patient intake and referral actions, the clinician
review token for urgency confirmation, and a facility token only for that
facility’s pending cases and milestones. SSE clients send `Last-Event-ID` to
resume from a prior integer event sequence. There is no production identity,
session service, real hospital dispatch or external notification provider.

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

## Current scope

Stages 1–8 provide the backend, local model and embedding integration, persistent
PostGIS/pgvector, clinician-supported urgency, synthetic facility matching, and
consent-aware simulated referral/notification APIs. Stage 9 adds the React portals.
Stage 9 production build and a synthetic end-to-end API workflow pass. The
development UI and API respond on loopback. A manual browser review of screen
navigation, responsive layouts, accessibility and media capture is still pending.
Urgency can only be assigned by a clinician or explicit synthetic scenario; no
autonomous triage, real hospital contact, paid API or public deployment is
allowed. Use synthetic patient information only.

## Development recovery

Read [AGENTS.md](AGENTS.md), [docs/implementation_plan.md](docs/implementation_plan.md),
and [docs/progress.md](docs/progress.md) before resuming work. Inspect Git history
and working-tree changes, verify the recorded state, then continue at the first
incomplete acceptance criterion. Preserve `.tools/` caches and uncommitted work.

See [docs/architecture.md](docs/architecture.md) for the approved architecture,
model plan, service boundaries, data flow, and staged implementation plan.
