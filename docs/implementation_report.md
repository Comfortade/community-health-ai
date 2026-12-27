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

## Stages 3–5

Not yet implemented. Update this report at each verified stage boundary with
actual implemented functionality, simulations, dependencies, model compatibility
and resource findings, tests, limitations and required user actions.
