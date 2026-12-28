# Implementation report

## Stage 1 — Backend foundation

**Implemented:** project-local uv/Python 3.11 environment, modular backend
structure, FastAPI app, `GET /health`, `GET /api/v1/status`, Pydantic Settings,
SQLAlchemy PostgreSQL/Psycopg engine and request-scoped session dependency,
dependency lock, README, architecture notes and local Git setup.

**Verification:** Pytest 4 passed; Ruff passed; `uv lock --check` passed. Uvicorn
started on `127.0.0.1:8765`; both endpoints returned HTTP 200 and the server was
stopped afterward. The API does not require a live database for these endpoints.

**Dependencies:** FastAPI, Uvicorn, Pydantic, Pydantic Settings, SQLAlchemy,
Alembic, Psycopg with binary extra, HTTPX; Pytest and Ruff for development.

**Limitations:** no database server, migrations, intake/case model, frontend,
model weights, ML framework, clinical logic, real referral or notification
integration is present yet. Pytest reports a Starlette deprecation warning for
the current HTTPX-based test client.

## Stages 2–5

### Stage 2 — Patient intake and database models (complete)

**Implemented:** UUID-backed Patient, PatientCase, EvidenceItem, Assessment and
CaseEvent models; enums and Pydantic schemas; an initial Alembic migration; patient
and case creation, case read, evidence create/list, and event list APIs. Case
creation adds a default assessment with urgency `unassessed` and an audit event.
Text, audio and image evidence are accepted. Audio/image files are content-checked,
size-limited, written locally under generated names with restrictive permissions,
and removed if the database transaction fails. Images are re-encoded without
carrying source metadata.

**Dependencies added:** Pillow 13.0.0 and `python-multipart` 0.0.37. No inference
dependencies or model artifacts were installed.

**Verification:** SQLite migration upgrade and Alembic drift check passed; the
PostgreSQL migration rendered successfully in offline mode. Pytest: 26 passed,
1 skipped. The skipped check requires an explicit `TEST_DATABASE_URL`. Ruff
passed. Uvicorn was bound only to `127.0.0.1:8765`; health/status and synthetic
patient, case, text evidence, evidence-list and chronological-event requests
returned expected responses. Uvicorn was stopped afterward.

**Limitations:** the API is an unauthenticated local prototype and must not be
exposed publicly. Storage is local demonstration storage; there is no file-serving
endpoint, inference, deletion/retention workflow, production access control or
database service provisioned here. Only synthetic data is appropriate. Pytest
emits an upstream Starlette deprecation warning for its HTTPX-based TestClient.

## Stage 3 — Model integration and inference

**Implemented:** provider-independent Pydantic contracts and protocols for speech,
language, vision and embeddings; deterministic mock providers; lazy sequential
model manager with timeouts, unload support, sanitized failures and basic latency
and memory metrics; MLX adapters for English Whisper Small, African Voices Naija
Small, Qwen3.5-2B and gated MedGemma. The speech router supports English and
Nigerian Pidgin. Raw transcripts and patient corrections remain distinct; Qwen
facts require source spans; visual output validation rejects diagnosis and
severity claims.

**Model artifacts and compatibility:** pinned model revisions, repository file
sizes, licenses, cache locations and checksums are recorded in `docs/models.md`.
Whisper Small and African Voices Naija Small are downloaded and Hub-verified in
the ignored project cache, and the Qwen3.5-2B shard is pinned and Hub-verified
there. After the user personally completed Hugging Face authentication and
gated-term acceptance, authenticated dry runs verified the original MedGemma
config and both BF16 shards without downloading them. The pinned 4-bit MLX
conversion was downloaded and Hub-verified in the ignored cache. MLX optional
dependencies are separate from core dependencies; installing the extra added
MLX 0.33.0, MLX-LM 0.32.2, MLX-VLM 0.8.6 and MLX-Whisper 0.4.3, plus transitive
Transformers/PyTorch packages, to the project `.venv` only.

**Verification:** 14 focused provider, manager and adapter tests passed; Ruff
passed. The authenticated original MedGemma revision was dry-run checked, and the
3.4 GB MLX 4-bit conversion was downloaded and Hub-verified across 14 files.
The current tool session could not access a Metal device, so no real model
inference is claimed. The API remains usable with mocks and without model files.

**Limitations:** English/Pidgin Whisper source downloads are not yet converted to
MLX format. MedGemma has a downloaded 4-bit conversion, but all local inference
needs a Metal-enabled Mac smoke check. `ffmpeg` is absent; WAV is the supported
initial smoke-test format.
The 16 GB M5 requires sequential loading and modest context limits. The original
MedGemma BF16 weights remain uncached; the user accepted the gated terms before
the compatible conversion was downloaded.

## Stage 4 — Structured late multimodal fusion

**Implemented:** typed observations retain IDs, modality, value, evidence source,
source spans, model/revision, verification state and limitations. Fusion preserves
all original observations, normalizes aliases, identifies exact duplicates,
detects explicit positive/negative conflicts, and keeps unknown, unavailable,
negative and positive states distinct. Missing information creates clarification
needs; it is not treated as absent.

**Verification:** 12 synthetic fusion tests passed, covering modality mixes,
missing/failed/invalid evidence, conflicts, provenance and limitations. Ruff
passed. Fusion emits evidence for review; it does not calculate clinical urgency.

## Stage 5 — Retrieval and LangGraph workflow

**Implemented:** weighted keyword retrieval, optional injected vector retrieval
and reciprocal-rank fusion with document/section provenance. Added versioned
knowledge-source and section schema plus PostgreSQL pgvector migration. No
authoritative documents were ingested and no production embedding model or vector
dimension was selected. LangGraph nodes validate intake and provider output,
fuse evidence, find missing information, retrieve, pause for clarification,
consolidate an unassessed summary and flag professional review. Clarifications
are bounded and can resume by case ID. Added case process, clarification, status
and assessment routes. PostgreSQL deployments use a Postgres checkpointer; tests
and local SQLite execution use an in-memory saver.

**Verification:** retrieval and workflow/API focused tests passed (10); the full
suite reported 62 passed, 2 skipped. Ruff and `uv lock --check` passed. SQLite
migration upgrade and Alembic drift check passed; PostgreSQL offline DDL rendered
with `VECTOR` columns. The API was bound only to `127.0.0.1:8765`: health/status,
synthetic patient/case creation, process, assessment and status requests all
passed; Uvicorn was stopped. No PostgreSQL server was available to verify durable
checkpointing.

**Safety and limitations:** urgency always remains `unassessed`; outputs require
professional review. No autonomous clinical triage, real dispatch, hospital
notification, real referral, frontend, facility data or SSE is implemented.
Synthetic data only. Local model inference is not verified in this session.

## Current stage verification summary

The full suite reports 62 passed, 3 skipped. Ruff and `uv lock --check` passed.
The PostgreSQL and model smoke tests remain opt-in; local inference needs
configured model paths and compatible hardware. See
[`docs/progress.md`](progress.md) for the exact checkpoint and next action.

## Approved model follow-through after Stage 5

The user completed Hugging Face browser authentication and gated MedGemma terms
personally. The official CLI stored its token outside the project; no credential
was entered in chat or committed. Authenticated dry runs verified the pinned
original MedGemma config and both BF16 shards (5.0 GB and 3.6 GB) without
downloading those shards. The compatible MLX 4-bit conversion at revision
`762746b7a72b0b68dd8fa3f9aea5dc3980674d23` was downloaded and verified across
14 files. Its weight SHA-256 is
`e43ccfa9407e7b940b62d8b30b5e7378a7095a674f1b757cbd2746f8cb80d0cd`.

Added an opt-in synthetic-image MedGemma adapter smoke test. The full default
suite passes with that and the Qwen smoke test skipped. MLX reports no Metal
device in this session, so model inference remains unverified. The downloaded
weights and HF cache remain ignored and untracked.
