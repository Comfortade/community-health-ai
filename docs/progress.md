# Development progress and recovery checkpoint

Updated: 2026-12-27

## Completed tasks

- Stage 1 backend foundation is present: uv project pinned to Python 3.11,
  FastAPI health/status API, environment settings, PostgreSQL SQLAlchemy
  engine/session configuration, docs and ignore rules.
- Git repository initialized locally; no remote configured and nothing pushed.
- Verified checkpoint commit created: `dc6600b`
  (`chore: checkpoint backend foundation and recovery plan`).
- Resumable-development safeguards added in `AGENTS.md`, this file and
  `docs/implementation_plan.md`.
- Reverified Stage 1: Pytest 4 passed; Ruff passed; `uv lock --check` passed;
  engine uses `postgresql+psycopg` with `pool_pre_ping=True`.
- Local API check completed: `/health` returned `{"status":"ok"}` and
  `/api/v1/status` returned development status; Uvicorn was stopped.
- Stage 2 S2.1 completed: existing configuration, session, dependency groups,
  routes and tests inspected; implementation will extend these components.
- Added Pillow 13.0.0 and `python-multipart` 0.0.37 through uv for safe image
  re-encoding and multipart upload handling; `pyproject.toml` and `uv.lock` were
  updated. No ML framework was added.
- Stage 2 S2.2 completed: UUID-backed Patient, PatientCase, EvidenceItem,
  Assessment and CaseEvent models plus language, injury, workflow, modality and
  review enums are implemented. SQLite metadata creation succeeded and model
  Ruff checks passed.
- Stage 2 S2.3 completed: Pydantic patient, case, evidence, assessment and event
  schemas added, including complaint/category validation and safe evidence
  response shapes. Focused schema/config tests passed (9 total); Ruff passed.
- Stage 2 S2.4 completed: Alembic initialized against `Base.metadata`; the first
  migration was generated and applied to a local SQLite integration database.
  `alembic check` reported no model/migration drift.
- Stage 2 S2.5 completed: private upload storage enforces a configurable byte
  limit, content/extension agreement, supported audio/image formats, generated
  references, traversal checks and 0700/0600 permissions. Pillow re-encodes images
  without carrying metadata. Six storage tests passed; Ruff passed.
- Stage 2 S2.6–S2.7 completed: patient/case create, case read, evidence create/list
  and case event list routes are implemented. Case creation adds an unassessed
  Assessment and `case_created` event. Evidence upload validates data before
  persistence and removes stored files when the database transaction fails.
- Stage 2 S2.8 completed: SQLite API/storage/schema tests pass and a separately
  marked PostgreSQL DDL/connection integration test exists. Current result is
  26 passed, 1 skipped (`TEST_DATABASE_URL` unset), with the upstream TestClient
  deprecation warning. Ruff and Alembic migration drift checks pass.
- Stage 2 S2.9 completed: README, architecture and implementation report now
  describe Stage 2 routes, database migration, supported uploads, security limits,
  test commands, local-only limitations and the optional PostgreSQL check.
- Initial live synthetic-data verification passed all exercised routes but found
  that same-second SQLite timestamps could reverse adjacent event order. Event
  timestamps now receive application-side UTC microseconds; an ordering assertion
  was added. The corrected behavior passed final live verification.
- Stage 2 S2.10 completed: full Pytest and Ruff checks passed; SQLite migration
  upgrade/drift checks and PostgreSQL offline migration rendering passed. Uvicorn
  ran only on `127.0.0.1:8765`; health/status, synthetic patient/case, text
  evidence, evidence listing and chronological event routes returned expected
  200/201 responses. The server was stopped after verification.

## Currently active task

- Stage 2 verified checkpoint: inspect and commit the completed Stage 2 diff.
  Then start Stage 3 S3.1 by checking the approved model cards, licenses/access,
  model revisions, artifact sizes and local runtime compatibility.

## Pending tasks

- Stage 2 verified checkpoint commit is pending; Stages 3–5 remain pending.
- Stage 3 tasks S3.1–S3.10: inspect approved model cards/licensing/runtime
  compatibility, provider interfaces, optional inference dependencies, model
  manager, structured adapters, gated-access handling and tests.
- Stage 4 tasks S4.1–S4.7: structured evidence observations, late fusion,
  conflict/missing-information handling and modality-combination tests.
- Stage 5 tasks S5.1–S5.9: hybrid retrieval, pgvector preparation, LangGraph
  workflow/resumption, endpoints, tests and final report.

## Files created or modified

- Existing Stage 1 files: `.python-version`, `.gitignore`, `.env.example`,
  `pyproject.toml`, `uv.lock`, `README.md`, `docs/architecture.md`, backend
  application/settings/database/API modules, and Stage 1 tests.
- Stage 2 files: Alembic config and initial migration; model enums/entities;
  patient/case/evidence/event schemas and routes; private storage service; SQLite
  and marked PostgreSQL tests; Pillow and multipart dependencies.
- Recovery files: `AGENTS.md`, `docs/implementation_plan.md`,
  `docs/progress.md`, and the baseline `docs/implementation_report.md`.
- `frontend/.gitkeep` and `data/.gitkeep` retain planned empty directories.

## Dependencies installed

- Runtime: Alembic 1.20.1, FastAPI 0.169.0, HTTPX 0.29.0, Pillow 13.0.0,
  Psycopg/Psycopg binary 3.3.11, Pydantic 2.14.4, Pydantic Settings 2.16.4,
  SQLAlchemy 2.1.10, Uvicorn 0.58.0, `python-multipart` 0.0.37.
- Development: Pytest 9.2.0 and Ruff 0.17.8.
- uv 0.14.0 and CPython 3.11.18 remain project-local under ignored `.tools/`;
  the configured `.venv` uses Python 3.11.18.

## Models downloaded

- None.

## Tests and checks

- Stage 1 Pytest: 4 passed.
- Stage 2 Pytest: 26 passed, 1 skipped; the optional live PostgreSQL connection
  test skipped because `TEST_DATABASE_URL` is unset. One upstream Starlette
  deprecation warning remains for the HTTPX-based TestClient.
- Ruff: passed after formatting the generated migration.
- uv lock consistency and Alembic SQLite migration/drift checks: passed.
- Stage 2 live local API verification passed; Uvicorn stopped.

## Blockers

- None for Stage 1 or recovery documentation.
- Stage 3 model access/license status and runtime compatibility have not yet been
  inspected. Do not accept gated terms or download model artifacts until the
  individual model checks are complete.

## Exact next action

1. Inspect the final Stage 2 staged diff, create its verified local commit, then
   resume with the official model/repository/license/runtime inspection in S3.1.
