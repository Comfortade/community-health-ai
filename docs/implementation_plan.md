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

## Stage 6 — Persistent infrastructure (complete)

- [x] S6.1 Pin and configure an ARM64-compatible PostgreSQL/PostGIS/pgvector
  Compose service, local-only port binding, health check and persistent volume.
- [x] S6.2 Verify server/image architecture and extension versions on Apple
  Silicon; document host-only Metal inference boundary.
- [x] S6.3 Add PostGIS/vector extensions and a 384-dimensional embedding column;
  apply all migrations against the real local PostgreSQL service and inspect
  schema constraints/indexes.
- [x] S6.4 Add a PostgreSQL retrieval repository and verify distance/nearest
  neighbor queries with synthetic vectors and a spatial nearest-facility query.
- [x] S6.5 Verify LangGraph checkpoints survive creation of a new app/checkpointer
  instance against the same local database.
- [x] S6.6 Integrate a local `intfloat/multilingual-e5-small` provider behind
  `EmbeddingProvider`, pin its revision, prefix query/passage text, mean-pool
  with the attention mask, normalize vectors, enforce 384 dimensions and unload.
- [x] S6.7 Verify actual local embedding inference and hybrid retrieval against
  synthetic reference text, including query/passage formatting and similarity.
- [x] S6.8 Update docs/progress, run unit and PostgreSQL integration tests/Ruff,
  inspect the staged diff and create a local checkpoint.

**Acceptance:** migrations, constraints, PostGIS and pgvector work on native
ARM64 containers; persistent workflow state is recoverable using a fresh
checkpointer; local E5 inference returns finite unit-length 384-vectors and
retrieval ranks the synthetic relevant passage; no model inference is moved to
the Linux database container. S6.1–S6.8 passed; the live PostgreSQL suite passed 5 tests, Alembic drift
check passed, and the default suite passed 64 with 8 expected skips.

## Stage 7 — Triage support and facility matching

- [x] S7.1 Add a clinical urgency enum distinct from injury categories. Only a
  clinician action or explicitly synthetic fixture may assign assessed urgency.
- [x] S7.2 Define a protocol-engine interface, immutable/versioned configuration,
  rule and evidence trace records, and clinician override/audit path. No clinical
  rules are supplied until clinically authored and validated.
- [x] S7.3 Add facility records for identifiers, type, WGS84 coordinates, address,
  reported capabilities, emergency services, tri-state availability, source,
  verification time and simulation flag.
- [x] S7.4 Add an idempotent configurable CSV importer for user-provided permitted
  Nigeria Health Facility Registry exports; document manual access steps. Never
  bypass registry controls. Seed clearly fictional demo facilities only.
- [x] S7.5 Implement OSRM adapter and routing mock; avoid transmitting patient
  coordinates to external services. Use PostGIS for nearby facility queries.
- [x] S7.6 Match by consented demo location and clinician-confirmed or synthetic
  requirements; filter known capabilities, retain unknown states, rank distance
  and travel estimate, and explain match/limitations.
- [x] S7.7 Test unknown capabilities/availability, unavailable facilities,
  geospatial ordering, routing failures and synthetic matching.
- [x] S7.8 Update docs/progress, verify and commit locally.

**Acceptance:** only synthetic or permitted registry facility rows are used;
unknown is distinct from unavailable; match results have source/time/simulation
labels and reasons; routing tests use mocks and no external coordinates.
S7.1–S7.8 passed; 69 portable tests passed with 9 expected skips, all 6 live
PostgreSQL integration checks passed, and Alembic drift check/Ruff passed.

## Stage 8 — Notifications and patient journey

- [x] S8.1 Model clinical urgency, referral status and patient journey as separate
  persisted state machines, with constrained transitions and audit events.
- [x] S8.2 Add consent records, persistent notification records and a transactional
  outbox with idempotency keys and retry/replay status.
- [x] S8.3 Implement facility-specific demo authorization and transactional
  referral acceptance so only one facility can become the active destination.
- [x] S8.4 Add facility search, referral create/accept/reject/read, patient journey
  update and clinician review endpoints with scope checks.
- [x] S8.5 Add authorized SSE streams with Last-Event-ID replay, heartbeats and
  duplicate-safe delivery; keep all notifications simulated.
- [x] S8.6 Create demonstration alerts only for clinician-confirmed/synthetic
  Immediate or Urgent cases and only with recorded consent. Include an emergency
  advice message not to wait for digital acceptance.
- [x] S8.7 Test authorization, concurrent acceptance, duplicate/outbox delivery,
  SSE reconnect/replay, consent, audit history and all state transitions.
- [x] S8.8 Update docs/progress, run portable and live checks, and commit locally.

**Acceptance:** persistence and audit accompany every allowed state change;
facility access is scoped; concurrency yields exactly one accepted destination;
replay is idempotent; all outgoing events are clearly simulated and no external
hospital is contacted.
S8.1–S8.8 passed; 77 portable tests passed with 11 expected skips, all 8 live
PostgreSQL integration checks passed, and Alembic drift check/Ruff passed.

## Stage 9 — Patient and professional frontend

- [x] S9.1 Create a Vite/React/TypeScript app with typed API client, reusable
  accessible components, mobile layouts and persistent demonstration banner.
- [x] S9.2 Build patient language selection, multimodal intake, progress/failure,
  clarification/transcript correction, assessment summary, facility map/matching
  and referral/journey tracking screens.
- [x] S9.3 Build professional dashboard, case detail/evidence/provenance, urgency
  review, facility-specific referral controls, live notifications and audit views.
- [x] S9.4 Add synthetic demo-account login, separate patient/professional roles,
  secure session handling and frontend/backend authorization checks.
- [x] S9.5 Verify the complete synthetic patient-to-care workflow, failure states,
  accessibility basics and responsive layouts in a browser.
- [x] S9.6 Add development scripts, deployment-independent local instructions,
  docs/progress/report updates and a local verified checkpoint commit.

**Acceptance:** both portals run locally, all requested screens are navigable,
API/session authorization is enforced server-side, SSE reconnects safely, and the
complete simulated journey passes without real patient data or external hospital
notifications.
S9.1–S9.6 are implemented. Stage 10's Playwright desktop/mobile journeys
verified navigation, failed-request feedback, responsive layouts and basic
accessibility using synthetic media and local demo accounts. Native model
inference remains a separately run host workflow and is not connected to browser
intake.

## Stage 10 — Full-stack verification and deployment readiness

- [x] S10.1 Add project-local Playwright configuration and tests without
  downloading a browser binary when the installed Google Chrome channel works.
- [x] S10.2 Verify patient and clinician flows at desktop and mobile viewports,
  including consent, validation/loading/error states and basic accessibility.
- [x] S10.3 Verify audio, image and transcript-correction uploads with generated
  synthetic media; verify the API retains evidence provenance and authorization.
- [x] S10.4 Verify clinician review, facility matching, simulated referral,
  notifications, acceptance and journey milestones across the real local stack.
- [x] S10.5 Verify both portals receive scoped SSE updates and unauthorized
  patient/clinician/facility access is rejected.
- [x] S10.6 Run one complete multimodal workflow with actual approved local model
  inference on synthetic audio and image inputs, then validate structured fused
  evidence. Keep this separate from mocked/browser workflow results.
- [x] S10.7 Add GitHub Actions jobs for Python tests/Ruff, frontend build and
  browser tests using runner-installed Google Chrome; do not expose services.
- [x] S10.8 Verify ARM64 Compose health/migrations and document host Metal vs
  container constraints and reproducible startup/test/demo steps.
- [x] S10.9 Check GRID3 source and license, then import a pinned dataset with
  attribution. Imported 35,773 valid unique GRID3 v3.0 facilities under CC BY
  4.0 after checksum and GeoPackage layer/CRS verification. Skipped 6,004 rows
  with missing coordinates and one duplicate ID; preserved fictional Lagos data.
- [x] S10.10 Complete security/deployment review, update docs/progress and create
  a local verified checkpoint. No public deployment, real notifications or paid
  APIs.

**Acceptance:** desktop/mobile browser tests exercise both role portals against
the local synthetic stack; all referral and authorization boundaries pass; SSE
updates are observed in both portals; a separate actual-model run validates
speech and visual evidence with source IDs; CI is reproducible; Compose and data
provenance are documented; no real patient or facility contact occurs.

## Stage 11 — Patient-centered application redesign (implementation complete;
manual compatibility review remains)

- [x] S11.1 Replace patient bearer-token entry with anonymous guest onboarding,
  revocable server-side sessions, HttpOnly cookies, expiry and case ownership.
- [x] S11.2 Redesign patient intake around a required first/preferred name and
  age-group choice (including explicit prefer-not-to-answer and five adult
  bands from 18–29 through 60–69 plus 70+), English/Pidgin, natural-language
  complaints and optional mixed modality/body-region inputs.
- [x] S11.3 Add original front/back body illustrations, accessible region
  selection with laterality and preserve selections as patient-reported evidence.
- [ ] S11.4 Move language copy into separate resources and route speech
  recognition by selected language. Native-speaker review of Pidgin remains.
- [ ] S11.5 Add browser-compatible audio recording/upload, transcript review and
  private validated format handling. Safari device verification remains.
- [ ] S11.6 Add separate camera/file photo controls, previews, removal and safe
  private storage. Safari/iOS camera permission verification remains.
- [x] S11.7 Connect actual approved local ASR, Qwen, MedGemma and E5 inference as
  the normal application path; retain explicit deterministic mock mode only for
  tests and labelled demos, and report failures without mock fallback.
- [x] S11.8 Improve adaptive clarification, evidence provenance, non-injury
  handling and patient-friendly summary.
- [x] S11.9 Preserve unassessed urgency and clinician review/override; add no
  unvalidated triage rules or automatic care denial.
- [x] S11.10 Add consented manual/device/map location options, PostGIS proximity
  search and OSRM routing without sending test coordinates externally; import
  licensed GRID3 v4 while preserving v3 fallback data.
- [x] S11.11 Complete consent-based simulated referral lifecycle and clinician
  dashboard updates while keeping facility scope checks.
- [x] S11.12 Apply consistent responsive accessible visual design and one clear
  prototype notice.
- [x] S11.13 Verify mocked browser journeys separately from actual local model
  inference, run backend/Postgres/Ruff/lock/frontend/browser checks, update all
  reports/checkpoints and leave only approved loopback servers running.

**Acceptance:** all supported inputs work without exposing patient tokens; the
patient can review/edit information and see what is simulated; professional
facility authorization remains enforced; actual model failures do not silently
yield mock findings; no unvalidated urgency or real notifications are added;
verification claims match tests actually run.

## Stage 12 — Platform-independent local inference and deployment

- [x] S12.1 Keep MLX optional for native Apple Silicon and introduce explicit
  runtime/device configuration with safe auto-detection and actionable errors.
- [x] S12.2 Implement PyTorch/Transformers Whisper, Qwen, MedGemma and E5 paths
  behind the same contracts, loading only approved pinned local snapshots.
- [x] S12.3 Keep the FastAPI core and mock workflows usable without MLX,
  Transformers, model weights, CUDA or Metal; never silently substitute mocks.
- [x] S12.4 Add CPU adapter/runtime contract tests and a portable CPU CI job;
  clearly separate mocked adapter tests from actual-model inference results.
- [x] S12.5 Remove architecture-specific Compose assumptions and add local
  Compose API/frontend targets plus optional NVIDIA CUDA override.
- [x] S12.6 Document host and Compose workflows for macOS, Windows and Linux,
  Hugging Face model setup, resource estimates, runtime limits and unsupported
  configurations.
- [x] S12.7 Verify Chrome desktop/mobile journeys and configure Firefox/WebKit
  only when their browsers are already available; do not download binaries
  without explicit authorization.
- [x] S12.8 Update architecture, progress and implementation report; verify API
  status, regressions, frontend build and Compose configuration; commit locally.

**Acceptance:** implemented and locally checked with the limitations recorded
in `docs/models.md`; actual CPU/CUDA inference and non-Apple Compose hosts remain
unverified. All approved model adapters implement the same structured
interfaces; MLX remains optional; CPU and compatible CUDA are supported by the
portable path; platform/device and model-cache failures are clear; backend and
frontend can run through a loopback-only Compose stack on both amd64 and arm64;
tests do not download models or silently use mocked inference; claims distinguish
verified and intended platforms.
