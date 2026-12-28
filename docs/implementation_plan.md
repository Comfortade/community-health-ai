# Implementation plan and acceptance criteria

This checklist is the canonical sequence for the approved Stages 1–5. Work in
order. Each task is complete only when its acceptance criteria are verified and
its result is recorded in `docs/progress.md`.

## Stage 1 — Backend foundation (complete)

- [x] Initialize the project in the existing uv/Python 3.11 environment.
- [x] Initialize local Git without configuring or pushing a remote.
- [x] Create the modular backend, frontend placeholder, tests, data and docs
  structure.
- [x] Add FastAPI, Uvicorn, Pydantic, Pydantic Settings, SQLAlchemy, Alembic,
  Psycopg and HTTPX; add Pytest and Ruff as dev dependencies; create `uv.lock`.
- [x] Implement environment settings, PostgreSQL engine/session configuration,
  `GET /health`, and `GET /api/v1/status`.
- [x] Add `.env.example`, `.gitignore`, README and approved architecture notes.
- [x] Verify tests, Ruff, lock consistency and local endpoint responses.

**Acceptance:** Python 3.11 is pinned; tests pass; Ruff and lock checks pass; local
API starts and both status routes return 200; no model or ML framework is installed.

## Stage 2 — Patient intake and database models

- [x] S2.1 Inspect existing settings, SQLAlchemy session, dependencies and tests;
  preserve them and add only what is missing.
- [x] S2.2 Implement UUID-backed SQLAlchemy models, enums, relationships, foreign
  keys and useful constraints for Patient, PatientCase, EvidenceItem, Assessment
  and CaseEvent, including all fields specified in the project brief.
- [x] S2.3 Implement matching Pydantic schemas, validation and explicit safe
  response shapes for those entities.
- [x] S2.4 Initialize Alembic against the application metadata and generate a
  migration for the Stage 2 schema. Keep PostgreSQL as the application database.
- [x] S2.5 Add private local audio/image storage with configurable limits, strict
  extension and content validation, generated file IDs, path traversal protection,
  and removal of unnecessary image metadata.
- [x] S2.6 Implement `POST /api/v1/patients` and `POST /api/v1/cases`.
- [x] S2.7 Implement `GET /api/v1/cases/{case_id}`, evidence create/list routes,
  and case event listing. Store only references for uploaded private files.
- [x] S2.8 Add portable SQLite unit tests and separately marked PostgreSQL-specific
  integration tests. Use synthetic fixtures only.
- [x] S2.9 Update `.env.example`, dependencies/lock only if needed, README, schema
  and API documentation, and the implementation report.
- [x] S2.10 Run Stage 2 tests and Ruff, verify local API startup and routes, update
  progress, inspect staged changes, and create a local Stage 2 commit.

**Acceptance:** all requested models and routes work with synthetic data; file
validation rejects unsupported or oversized content and blocks traversal; SQLite
unit tests pass; PostgreSQL-only tests are identified separately; migration
autogeneration produces no unexpected schema diff; Ruff passes.

## Stage 3 — Model integration and inference

- [x] S3.1 Inspect official model cards, licenses/access requirements, revisions,
  artifact sizes, supported formats, Python compatibility and Apple Silicon
  runtimes for all four approved model IDs. Record sources and evidence.
- [x] S3.2 Check each model’s license/access status. Do not accept terms or use
  credentials on the user’s behalf. Continue work for any model blocked by access.
- [x] S3.3 Select compatible local runtime paths, preferring MLX when supported;
  use a Transformers adapter only where the approved model lacks suitable MLX
  support. Document runtime and memory limits for this M5/16 GB/ARM64 Mac.
- [x] S3.4 Add separate optional inference dependency groups/extras; keep the core
  backend install free of large ML frameworks.
- [x] S3.5 Define validated provider-independent `SpeechRecognizer`,
  `LanguageProcessor`, `VisionProcessor` and `EmbeddingProvider` interfaces and
  deterministic mock adapters.
- [x] S3.6 Implement a lazy configurable model manager with unload support,
  sequential inference, timeouts, graceful failures and basic latency/resource
  measurements.
- [x] S3.7 Implement English/Pidgin ASR routing, original transcript preservation
  and correction flow; implement structured language extraction with source text;
  implement visual-only evidence extraction with explicit limits.
- [x] S3.8 Download approved model artifacts individually only after compatibility,
  size and license checks; record exact revisions and verify formats/checksums.
  Never accept gated terms or silently substitute a model.
- [x] S3.9 Add mock-based tests and optional separately marked local-model smoke
  tests that are not part of default CI.
- [x] S3.10 Run tests/Ruff, verify local API, update progress/report/docs, and
  commit the verified stage locally.

**Acceptance:** every provider returns validated structured data; default tests
need no models/network; routing and transcript correction preserve patient intent;
vision outputs only observable characteristics and limitations; optional runtime
dependencies are separate; each downloaded model has an approved repository,
revision and license record or an explicit documented blocker; no paid inference.

## Stage 4 — Structured late multimodal fusion

- [x] S4.1 Define a modality-independent `EvidenceObservation` with observation
  and evidence IDs, modality, type/value, supporting source, model/revision,
  limitations and verification state.
- [x] S4.2 Implement fusion over validated observations, preserving source
  provenance and the original evidence.
- [x] S4.3 Normalize equivalent concepts without losing raw observations; identify
  duplicates while retaining complementary evidence.
- [x] S4.4 Detect explicit conflicts, distinguish unknown/unavailable/negative/
  positive, and generate missing-information clarification needs.
- [x] S4.5 Return a consolidated patient evidence object without interpreting
  missing evidence as absence or averaging arbitrary confidence values.
- [x] S4.6 Test text-only, audio-only, image-only, text+audio, text+image, all
  modalities, missing modalities, conflicts, failed inference and invalid model
  output.
- [x] S4.7 Run tests/Ruff, update progress/report/architecture docs, and commit
  the verified stage locally.

**Acceptance:** all fusion cases are deterministic and covered; provenance and
limitations survive normalization; missing, unavailable, negative and positive
states remain distinct; failed/invalid input is routed to clarification or review.

## Stage 5 — Knowledge retrieval and LangGraph orchestration

- [x] S5.1 Implement keyword, semantic-vector and hybrid retrieval with reciprocal
  rank fusion, document/section metadata, references and provenance.
- [x] S5.2 Prepare PostgreSQL pgvector integration and ingestion metadata for
  authoritative guidance (version, URL, licensing, checksum) without ingesting
  restricted materials. Add clearly labeled synthetic test documents.
- [x] S5.3 Define explicit LangGraph state and controlled transitions for all
  approved workflow nodes: intake validation, modality processing/output
  validation, evidence fusion, missing-information detection, retrieval,
  clarification generation/pause, assessment consolidation and professional-review
  flagging.
- [x] S5.4 Support workflow resume after new patient input, persist state by case
  ID, bound retries and prevent infinite clarification loops.
- [x] S5.5 Implement process, assessment, clarification and case status endpoints.
- [x] S5.6 Ensure assessment responses include reported symptoms, suspected injury
  categories, multimodal observations and sources, missing/conflicting information,
  references, clinician summary and professional-review requirement. Keep clinical
  urgency unassessed except labeled synthetic fixtures.
- [x] S5.7 Test retrieval ranking/provenance and graph transitions, resumption,
  invalid evidence, conflicts, bounded retries and review routing with no external
  service or model requirement.
- [x] S5.8 Update README, architecture, implementation report, environment and
  dependency lock as needed; run all tests/Ruff and verify local endpoints.
- [x] S5.9 Inspect and create the final local stage commit; report actual
  functionality, simulations, model compatibility/resource findings, verification,
  limitations, commands and required user actions. Do not push.

**Acceptance:** hybrid retrieval returns traceable ranked sections; graph state is
resumable and bounded; required endpoints work; mock/default tests pass offline;
no autonomous clinical urgency or real dispatch/notifications are implemented;
documentation accurately distinguishes implemented, simulated and blocked work.

## Approved model follow-through after Stage 5

- [x] M6.1 Check Hugging Face authentication state without exposing identity or
  credentials; let the user complete official browser authentication personally.
- [x] M6.2 Verify access to the original MedGemma config and both weight shards
  at an immutable revision using dry runs only.
- [x] M6.3 Download the compatible MLX 4-bit conversion at an immutable revision
  into ignored `.tools/hf-cache`; verify all files and record the weight digest.
- [x] M6.4 Add an opt-in synthetic-image MedGemma smoke test alongside Qwen’s
  opt-in local test; keep both out of default model-free CI.
- [x] M6.5 Run the full suite and Ruff; run model smoke tests only if this session
  has Metal access. Record inference as unverified otherwise.
- [x] M6.6 Update model/progress/report docs and create a local checkpoint. Do not
  stage credentials, caches or model weights.
- [x] M6.7 Investigate Metal availability in the host and sandbox; obtain the
  required outside-sandbox authorization for native smoke tests.
- [x] M6.8 Verify all four approved models individually using synthetic inputs;
  record latency, process peak RSS, structured output and unload behavior.
- [x] M6.9 Keep native results distinct from mocked tests, update reports and
  progress, rerun the default suite and static checks, and checkpoint locally.

**Acceptance:** authenticated access and pinned artifact provenance are recorded;
no credential is logged or committed; the 4-bit conversion is verified; default
tests need no network or model files; native inference claims require a
successful Metal-enabled test. M6.7–M6.9 passed on the Apple M5 outside the
sandbox with synthetic inputs for each of the four approved models.
