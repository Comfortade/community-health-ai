# Development progress and recovery checkpoint

Updated: 2026-12-27

## Completed tasks

- Stage 1 backend foundation is present in the repository: uv project pinned to
  Python 3.11, FastAPI health/status API, environment settings, PostgreSQL
  SQLAlchemy engine/session configuration, docs and ignore rules.
- Git repository initialized locally; no remote was configured and nothing was
  pushed.
- Resumable-development safeguards were added in `AGENTS.md`, this file and
  `docs/implementation_plan.md`.
- Reverified Stage 1: `pytest` 4 passed; Ruff passed; `uv lock --check` passed;
  SQLAlchemy engine selected `postgresql+psycopg` with `pool_pre_ping=True`.
- Local API endpoint check was completed in the prior work session: `/health`
  returned `{"status":"ok"}` and `/api/v1/status` returned a development status
  response. Uvicorn was stopped after the check.

## Currently active task

- Stage 1 verified checkpoint: stage these verified files and create the first
  local Git commit, then begin Stage 2 task S2.1.

## Pending tasks

- Stage 2 tasks S2.1–S2.10: intake/database models, schemas, Alembic migration,
  secure local upload storage, patient/case/evidence/event APIs, tests and docs.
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
- Recovery files: `AGENTS.md`, `docs/implementation_plan.md`,
  `docs/progress.md`.
- `frontend/.gitkeep` and `data/.gitkeep` retain planned empty directories.

## Dependencies installed

- Runtime: Alembic 1.20.1, FastAPI 0.169.0, HTTPX 0.29.0,
  Psycopg/Psycopg binary 3.3.11, Pydantic 2.14.4, Pydantic Settings 2.16.4,
  SQLAlchemy 2.1.10, Uvicorn 0.58.0.
- Development: Pytest 9.2.0 and Ruff 0.17.8.
- uv 0.14.0 and CPython 3.11.18 remain project-local under ignored `.tools/`;
  the configured `.venv` uses Python 3.11.18.

## Models downloaded

- None.

## Tests and checks

- Stage 1 Pytest: 4 passed; one upstream Starlette deprecation warning about
  `httpx`-based `TestClient`.
- Stage 1 Ruff: passed.
- uv lock consistency: passed.
- Local API startup and both required Stage 1 endpoint requests: passed; server
  stopped after verification.

## Blockers

- None for Stage 1 or recovery documentation.
- Stage 3 model access/license status and runtime compatibility have not yet been
  inspected. Do not accept gated terms or download model artifacts until the
  individual model checks are complete.

## Exact next action

1. Inspect the staged diff and create the verified checkpoint commit for the
   existing Stage 1 files plus recovery documentation.
2. Start S2.1 by re-reading the current models, schemas, API, settings and tests;
   then implement Stage 2 incrementally and update this file after each meaningful
   task.
