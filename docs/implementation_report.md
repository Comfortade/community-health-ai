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
Native inference was subsequently verified on the M5 outside the sandbox after
confirming the host reports Metal support. The sandbox itself cannot access a
Metal device. All four final model checks passed with synthetic inputs; metrics
and conversion details are in the native inference section below.

**Limitations:** Whisper WAV inputs are read and resampled in-process; MP3/FLAC/
Ogg still need `ffmpeg`, which is absent and was not installed. The 16 GB M5
requires sequential loading and modest context limits. Original MedGemma BF16
weights remain uncached; the approved MLX 4-bit conversion was used.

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
checkpointing at that stage; this was subsequently verified under Stage 6.

**Safety and limitations:** urgency always remains `unassessed`; outputs require
professional review. No autonomous clinical triage, real dispatch, hospital
notification, real referral, frontend, facility data or SSE is implemented.
Synthetic data only. Local inference is verified for the four models below.

## Current stage verification summary

The current default suite reports 64 passed, 8 skipped (three live PostgreSQL
checks and five local-model checks are opt-in). The PostgreSQL integration suite
passed 5 tests against the ARM64 Compose
database. Ruff and `uv lock --check` passed. See
[`docs/progress.md`](progress.md) for the exact checkpoint and next action.

## Stage 6 — Persistent infrastructure (complete)

**Implemented:** added a local-only Compose database on `wodby/postgres:17-postgis`
with its ARM64-specific pinned image digest, persistent Docker volume, health
check and port bound to `127.0.0.1`. It runs PostgreSQL 17.12 on aarch64, PostGIS
3.5.7 and pgvector 0.8.6. Alembic now enables PostGIS and fixes E5 embeddings at
384 dimensions. The live schema drift check excludes only PostGIS-owned catalog
tables. Docker Desktop and Compose were already installed; no system software was
installed.

**Embedding provider:** added the optional local Torch/Transformers dependency
group and `LocalE5EmbeddingProvider` for MIT-licensed
`intfloat/multilingual-e5-small` revision
`614241f622f53c4eeff9890bdc4f31cfecc418b3`. It uses MPS when available, CPU as a
local fallback, `query:`/`passage:` prefixes, attention-mask mean pooling,
384-dimensional L2-normalized vectors, a 512-token limit and explicit unload.
Selected model files are ignored under `.tools/hf-cache`; six cached files were
verified. Model weight SHA-256:
`1a55775f53449dac10a2bcbc312469fac40b96d53198c407081a831f81c98477`.

**Verification:** Alembic upgrade and drift check passed on the real local
database. Runtime inspection confirmed linux/arm64, PostGIS 3.5.7, pgvector 0.8.6
and a 384-dimensional column. Five PostgreSQL tests passed: live connectivity,
extensions, PostGIS distance ordering, pgvector nearest passage and reading
LangGraph state after opening a fresh checkpointer. Actual E5 MPS inference on
synthetic text returned unit-length vectors; cold query/model load took 4.27 s,
warm passage took 75.5 ms, and process peak RSS was 799,424,512 bytes (762 MiB).
E5 hybrid retrieval ranked a synthetic wrist-related passage above an unrelated
ankle passage. These tests do not measure clinical or multilingual quality.

**Limitations:** no authoritative guidance has been ingested. Docker Desktop is a
local development dependency and the persistent demo DB uses a documented
development password. Model inference remains host-side; it is not placed inside
the Linux database container. The Docker data volume is intentionally retained.

## Native Apple Silicon inference verification

The Mac is ARM64 Apple M5 with a 10-core GPU. `system_profiler` reports
`Metal: Supported`; MLX inside the managed sandbox reports no available Metal
device. Running the smoke tests outside the sandbox resolved that access limit.
No system software or model was installed/downloaded for this verification.
Whisper checkpoints were converted from their already cached, pinned source
weights using the official MLX Whisper converter at commit
`796f5b53cab69a3d48a44233ce21aae889e94a08`; converted files remain ignored under
`.tools/native-mlx/`. Tests ran serially, one model per fresh process. Audio was
created with macOS speech synthesis and converted to WAV; the image was a
generated blue rectangle on gray. All inputs were synthetic and non-identifiable.

| Model | Result | Inference latency | Process peak RSS | Structured output / unload |
|---|---:|---:|---:|---|
| Whisper Small (`openai/whisper-small`) | Passed | 1.52 s | 794,361,856 bytes (758 MiB) | Non-empty transcript and timed segments; provider unloaded |
| African Voices Naija Small | Passed | 1.17 s | 763,691,008 bytes (728 MiB) | Non-empty Pidgin transcript and timed segments; provider unloaded |
| Qwen3.5-2B | Passed | 5.34 s | 1,485,553,664 bytes (1,417 MiB) | Pydantic facts retained exact source text and source spans; provider unloaded |
| MedGemma 1.5 4B, approved MLX 4-bit conversion | Passed | 6.52 s | 1,777,844,224 bytes (1,695 MiB) | Pydantic visible observations/limitations validated; provider unloaded |

Latency is the `ModelManager` call duration, including lazy model load where it
occurs inside that operation. Process peak RSS is the OS process high-water mark
in each isolated test process, not incremental model-only memory. The values are
specific to this M5, installed package versions, synthetic inputs and short
prompts; they are not throughput or clinical-quality benchmarks. An earlier
native attempt exposed adapter issues: external-`ffmpeg` WAV dependence, Qwen
chat formatting/sampling, and MedGemma image prompt/output formatting. Those were
fixed before the final passing run. Default mocked tests remain separate and do
not count as native model results.

## Stage completion and remaining implementation

Stages 2, 3, 4 and 5 are complete against their documented acceptance criteria;
Stages 2, 4 and 5 are fully implemented and verified. Stage 3 now also has four
successful native smoke checks. This does not mean the whole approved product
architecture is implemented: the following work remains outside the completed
Stage 2–5 scope or is an explicit deployment/data dependency:

- Build the React/TypeScript mobile-responsive multilingual frontend.
- Provision PostgreSQL/PostGIS and verify real migrations, pgvector operations,
  and durable Postgres LangGraph checkpoint/resumption.
- Select and ingest licensed authoritative healthcare guidance, configure a
  production embedding model/vector dimension and verify retrieval quality.
- Add facility data, OpenStreetMap/OSRM routing, simulated referral workflows,
  professional review/notification simulation, and REST/SSE coordination.
- Add Docker Compose and GitHub Actions, plus production authentication,
  authorization, retention and operational controls.
- Test real audio formats beyond WAV without installing system FFmpeg.
- Evaluate model quality, quantization, multilingual accuracy and workflow
  behavior with an approved, professionally reviewed validation protocol; the
  current synthetic smoke tests establish loading and interface behavior only.

Urgency remains unassessed; there is no autonomous clinical triage, emergency
dispatch or real hospital notification.

Stages 7–9 are implemented and verified. Stage 10 completed the desktop/mobile
browser review, full simulated referral journey, actual local multimodal smoke
workflow, CI configuration, Compose checks and GRID3 v3.0 source import; details
and current limitations follow below.

## Stage 7: triage support and facility matching

Implemented `ClinicalUrgency` as `unassessed`, `immediate`, `urgent`,
`lower_assessed_urgency` and `uncertain`, separately from suspected injury
categories. Legacy synthetic urgency labels migrate to `uncertain`; no previous
label is semantically mapped to a new level. The versioned protocol interface
returns `unassessed` because no clinically authored rules are configured.
Explicit clinician or labeled fixture assignments are persisted with protocol,
evidence, actor and override trace fields. Authentication for clinician actions
is part of Stage 8.

Added source-labelled facility records, tri-state availability and capability
states; a configurable, permission-gated, idempotent CSV importer; fictional
Lagos seed fixtures; PostGIS radius matching; and an injectable OSRM router.
Matching requires explicit demo-location consent, an explicitly synthetic
location and authorized care requirements. Unknown capability and availability
are preserved in limitations. Unavailable facilities are excluded. OSRM rejects
non-synthetic locations; tests use `MockRouter`. The registry action is manual:
the user must obtain permitted registry access and provide a CSV export. No
registry data was downloaded.

**Verification:** migration and Alembic drift check passed against the local
ARM64 PostgreSQL/PostGIS/pgvector service; PostgreSQL integration tests passed,
including PostGIS facility radius matching and cleanup. Portable tests cover
unknown/unavailable states, consent gates, route simulation, CSV authorization
and idempotency, protocol no-rule behavior, and distance ranking. The updated
default suite and Ruff results are recorded in the current progress checkpoint.

## Stage 8: notifications, referrals and patient journey

Added a patient-owned demo account scope, local configurable bearer roles for
patient, clinician reviewer and facility professionals, consent create/revoke,
persisted referral and patient-journey state machines, idempotency keys, and a
partial unique index allowing at most one accepted facility per case. Referral
and journey actions write case audit events. A transactional outbox produces
persisted simulated notification records; retries/replays are idempotent and
notifications never reach an external provider. SSE is recipient-scoped and
replays events after `Last-Event-ID` with keep-alive frames.

REST endpoints cover facility search, referral creation and status,
acceptance/decline/cancellation, patient and facility journey milestones,
clinician review, facility inbox, consent, professional case detail and
notification list/stream. Simulated immediate/urgent alerts are created only
after clinician assignment and case-detail plus synthetic-location consent.
The alert message explicitly says not to wait for digital acceptance. Example
demo credentials are configured for local demonstration only and are not
production authentication.

**Verification:** migrations and Alembic drift checks passed on local
PostgreSQL. Portable tests verify consent, roles/scopes, idempotency, outbox
deduplication, journey transitions, audit events, and simulated alerts. Live
PostgreSQL integration tests verify persistence, facility-scoped SSE replay, and
two simultaneous acceptance attempts with exactly one winner. No external
notifications or real hospital contacts were made.

## Stage 9: frontend source checkpoint

Created a Vite/React/TypeScript app with a typed API client, local demo login,
patient and professional layouts, English/Nigerian Pidgin selection, text and
audio intake, photo/audio uploads, manual transcript correction, progress and
failure feedback, clarification, evidence summary, Leaflet facility map,
consent-gated matching, referral tracking, facility-scoped dashboards, evidence
viewer, clinician urgency review, journey controls, live SSE panel and audit
history. Added local-only CORS for the Vite development origins.

The UI explicitly reports that intake uploads are stored but model inference is
not connected to this screen. It does not present model outputs as clinical
findings. Tokens stay in browser session storage, and the API enforces patient,
reviewer and facility scopes.

**Verification:** after user approval, Node.js 26.15.1 and npm 11.21.3 were
installed with Homebrew. `npm install` added 73 packages and reported zero
vulnerabilities; the esbuild install script was explicitly approved and rebuilt.
`npm run build` passed TypeScript and Vite production compilation. A synthetic
API test passes the full patient intake, clarification, clinician review,
fictional facility match, consent, referral acceptance, notification and journey
milestones. Both development servers return HTTP 200 on loopback; Swagger and
the Vite-origin CORS preflight also return 200.

Stage 9 browser verification is completed under Stage 10 below. No model
inference is wired to the browser intake; uploaded media and transcript
corrections remain visibly separate from the native model workflow.

## Approved model follow-through after Stage 5

The user completed Hugging Face browser authentication and gated MedGemma terms
personally. The official CLI stored its token outside the project; no credential
was entered in chat or committed. Authenticated dry runs verified the pinned
original MedGemma config and both BF16 shards (5.0 GB and 3.6 GB) without
downloading those shards. The compatible MLX 4-bit conversion at revision
`762746b7a72b0b68dd8fa3f9aea5dc3980674d23` was downloaded and verified across
14 files. Its weight SHA-256 is
`e43ccfa9407e7b940b62d8b30b5e7378a7095a674f1b757cbd2746f8cb80d0cd`.

Added individually selectable opt-in smoke tests for all four native model
paths. Final native verification passed on the M5 outside the sandbox, with
metrics above. Default tests remain model-free and skip all four native checks.
The downloaded weights, converted weights, converter source and HF cache remain
ignored and untracked.

## Stage 10: full-stack verification and deployment readiness

Added project-local Playwright desktop/mobile projects using installed Google
Chrome (`channel: "chrome"`), with no browser binary download. Synthetic WAV and
PNG inputs drive patient intake, Pidgin selection, transcript correction,
clarification, professional review, fictional facility matching, referral
notification/acceptance and en-route/arrived/admitted milestones. Assertions
cover patient/clinician/facility SSE updates, role boundaries, accessible API
error feedback, browser console errors and mobile horizontal overflow. Ignored
screenshots are stored under `frontend/test-results/screenshots/`.

Added a macOS GitHub Actions workflow for locked Python dependency sync, Pytest,
Ruff, npm install/build and Playwright. CI uses a clean SQLite schema and
fictional seeds so it requires neither Docker nor model artifacts. Local
browser tests use the PostgreSQL Compose service. The ARM64 database container
was healthy, Alembic migrations applied, fictional fixtures seeded and no
external notifications sent. Metal inference remains a host-only task; the
database container does not provide Apple Metal.

The actual native synthetic audio/text/image workflow passed through Whisper
Small, Qwen3.5-2B and MedGemma 1.5 4B, with validated transcript correction,
structured evidence provenance, fusion, clarification/resumption, model unload
and professional-review-required output while urgency remained unassessed.
Measured latencies were 1,308.5 ms, 6,871.8 ms and 13,639.6 ms respectively.
Process peak RSS values were 789,463,040 bytes after Whisper and a cumulative
1,875,836,928 bytes after Qwen and MedGemma; this is process high-water RSS, not
isolated per-model peak memory. This is an engineering smoke check, not clinical
validation. The Playwright/API workflow is mocked with respect to AI inference.

GRID3 Nigeria Health Facilities v3.0 official HDX metadata and release notes
identify CC BY 4.0 terms and 23-state-plus-FCT coverage that excludes Lagos.
The 33,513,472-byte GeoPackage was verified by SHA-256
`db66a5536009c8fc39b30b25b80fd7b99e9f54d8baba40f9f29a005e839f81bd`. Of 41,778
source rows, 35,773 facilities with valid coordinates and unique source IDs were
imported; 6,004 rows lacked coordinates and one additional row duplicated a
valid source ID. The second full import updated the same rows without duplicates.
All imported capability and availability values remain unknown, and all records
are labeled as non-simulated source records. Source notes characterize the data
as non-exhaustive and non-validated. Fictional Lagos facilities remain for the
synthetic browser journey. The newer v4.0 listing was not imported because
verifiable use terms were not available in the reviewed metadata. The dataset
file remains local and ignored by Git; [provenance and mappings](facility_data.md)
record the import details.

**Current Stage 10 verification:** Python suite 80 passed, 11 optional skips;
Ruff, `uv lock --check`, and frontend production build passed. All 6 Playwright
desktop/mobile journey, accessible failure-state and delayed loading-state tests
passed against both PostgreSQL and isolated SQLite. Live PostgreSQL integration
passed 8/8 after the GRID3 import, and Alembic found no schema
drift. API health, status, Swagger and Vite returned on loopback and both app
servers remain running. A sandboxed Chrome attempt failed because the sandbox
could not manage browser processes; the authorized local run passed on the same
installed Chrome binary. No browser binary or model framework was downloaded for
Stage 10. Stage 10 is complete; no public deployment or contact with a real
facility occurred.

## Stage 11: patient-centered application redesign

### Implemented

- Account-free onboarding requires a first/preferred name and an age-group
  choice. Adult bands are 18–29, 30–39, 40–49, 50–59, 60–69 and 70+; patients
  can explicitly choose “Prefer not to answer.” It creates
  opaque, expiring and revocable guest sessions.
  The API stores only a digest, uses an HttpOnly/SameSite cookie, and binds case
  access to that guest. Professional login and facility scope checks remain
  separate. No patient token is put in frontend code or URLs.
- The patient portal accepts natural-language concerns and optional audio, photos
  and structured body locations. It now has original front/back body illustrations
  with accessible text controls, optional laterality, upload previews/removal,
  codec-aware recording, transcript correction and patient-centered summaries.
- English/Pidgin resources remain separate. Language selection routes ASR to the
  approved English Whisper or African Voices model. Patient corrections remain
  distinct from raw ASR output.
- Actual local models are the default. Qwen and MedGemma process sequentially;
  explicitly selected mock mode is labeled. Missing local model/runtime failures
  return an error and do not silently switch to mock output. E5 is verified in
  the retrieval provider, but there is no authoritative clinical corpus loaded,
  so no E5-backed clinical guidance is claimed.
- Patient location is used only after consent; patients can use device location,
  enter coordinates or select a point. PostGIS performs proximity search. OSRM
  receives only locations explicitly marked synthetic. Facility capability and
  availability remain unknown unless independently verified.
- Clinician review, case-level professional authorization, simulated referral,
  facility accept/reject and patient journey statuses retain persistent event
  history and portal updates. No actual hospital was contacted and no automatic
  clinical urgency rule was added.
- Official GRID3 Nigeria Health Facilities v4.0 was verified as CC BY 4.0, version
  October 2026, 70,235 source rows, and 36 states plus FCT. The ignored source file
  is 69,134,334 bytes (SHA-256
  `0eea1d7a5c44143cac9d82819c2f8d57e6646ab997e2f4784ec5fc9ac2c3eb44`). 58,529
  rows with usable spatial/source fields were imported; 11,706 rows were skipped.
  The existing 35,773 v3 rows remain as fallback, but matching prefers v4 to avoid
  returning duplicate versions. See `docs/facility_data.md`.

### Verification

- Backend: `pytest -q` passed **90**, skipped **11** optional tests. Ruff passed.
- PostgreSQL: Compose database healthy; `alembic upgrade head` succeeded;
  `alembic check` reported no schema drift; live PostgreSQL integration passed
  **8/8**.
- Frontend: Playwright passed **8/8** desktop/mobile Chrome cases, including the
  full synthetic patient journey, accessibility-visible errors/loading, evidence
  review, facility matching, referral lifecycle and original front/back body
  illustration. The tests explicitly used mock AI. Screenshots are saved at
  `frontend/test-results/screenshots/desktop-chrome-patient-summary.png`,
  `desktop-chrome-clinician-case.png`, `mobile-chrome-patient-summary.png` and
  `mobile-chrome-clinician-case.png`. Clinician screenshots capture the selected
  case detail panel so older synthetic queue fixtures do not obscure it.
- Actual native model checks used one process per model, synthetic input, validated
  structured output and confirmed unload. Latest isolated inference latency and
  process peak RSS:

  | Approved model | Inference latency | Process peak RSS |
  | --- | ---: | ---: |
  | Whisper Small (English) | 1,699.1 ms | 736,608,256 B |
  | African Voices Naija Small | 1,471.6 ms | 681,820,160 B |
  | Qwen3.5-2B | 6,608.0 ms | 819,773,440 B |
  | MedGemma 1.5 4B (approved MLX 4-bit) | 7,090.6 ms | 1,294,745,600 B |
  | Multilingual E5 Small (query) | 3,418.8 ms | 943,636,480 B |
  | Multilingual E5 Small (passage) | 58.4 ms | 943,636,480 B |

- A separate end-to-end actual-model Pidgin workflow used synthetic speech and
  image plus corrected text. African Voices, Qwen and MedGemma produced structured
  evidence; seven structured observations were fused from six records in 46.6 s.
  These actual inference results are distinct from mocked Playwright outputs.
- The approved models and runtime were already cached. Stage 11 installed no
  dependencies or AI models. The v4 facility dataset is source data, not a model.

### Remaining manual limitations

- Pidgin copy requires review by a Nigerian Pidgin speaker; it should not be
  treated as fully localized before that review.
- Real Safari and iOS recording/camera permissions, codec support and file chooser
  behavior require device testing. Automated browsers used Google Chrome only.
- External map tiles can be unavailable offline. The app has manual coordinates.
  GRID3 is static and non-exhaustive; imported records do not prove facility
  operation, suitability, services or capacity. No authoritative guidance corpus,
  validated triage protocol, emergency dispatch or production deployment exists.

The API and frontend are intended to remain bound to `127.0.0.1` for manual
inspection. The API should run with `INFERENCE_MODE=local`; the browser test
results above were produced in explicit mock mode. No remote Git push or public
service deployment was performed.

## Stage 12 — Platform-independent inference and local Compose (2026-12-29)

**Implemented:** MLX remains optional and Apple Silicon only. Added a separate
PyTorch/Transformers extra and providers for the same approved Whisper Small,
African Voices Naija Small, Qwen3.5-2B and MedGemma 1.5 4B model families.
Transformers providers use pinned local snapshots, structured contracts, lazy
loading and explicit unload; they do not download weights or fall back to mock
outputs. E5 continues to use the portable Transformers embedding provider. Runtime
and device selection (`auto|mlx|transformers`, `auto|cpu|cuda|mps`) is visible in
the status API. A failed or unsupported runtime is reported as unavailable.
The FastAPI core and explicit mock mode remain usable without MLX or Transformers.

Added portable API and static frontend Docker images, multi-architecture local
Compose configuration, an optional NVIDIA CUDA override, and an idempotent local
Compose environment initializer. Compose binds services to loopback. README and
architecture docs now cover macOS, Windows and Linux host workflows, local model
setup, Hugging Face/MedGemma access, resource estimates and limits. Added an
Ubuntu CPU runtime/contract CI job. GitHub-hosted CI has not run.

**Verification:** `pytest -q` passed **100**, skipped **11**. Skips include
PostgreSQL-only and opt-in model checks. Ruff passed. `uv lock --check` passed.
The frontend TypeScript check and production Vite build passed. Both normal and
CUDA-override `docker compose config --quiet` checks passed. The prior Stage 11
Playwright run passed **8/8** synthetic desktop/mobile Chrome tests. Firefox and
Playwright WebKit browsers are unavailable on this host, so no Firefox/Safari
browser claim is made. The frontend bundle is browser/host independent by
construction, but only Chrome was exercised here.

**Actual inference distinction:** the existing five-model smoke results in
`docs/models.md` are actual MLX inference on Apple Silicon and remain verified.
The new Transformers adapter tests use fake model boundaries; they are contract
tests, not actual inference. The sandboxed PyTorch probe reports unavailable due
to a native Xbyak startup abort, while an approved unsandboxed probe confirmed
CPU and MPS availability on this Mac. A real Transformers CPU Whisper run then
passed with the cached pinned checkpoint and synthetic speech: 3,766 ms latency,
1,568,300,597 bytes peak RSS, correct transcript and successful unload. No
actual Transformers CUDA, Windows/Linux host, or amd64 Compose image run has
been performed.
No models, browser binaries or system software were downloaded/installed for
this stage.

**Limitations:** standard PyPI model packages may need a host-compatible PyTorch
build, particularly for CUDA. Model snapshots must be present locally before
inference. The Transformers Whisper path currently accepts WAV only. Planning
resource estimates are not measured minimums. Docker configuration was parsed,
not rebuilt or exercised across the other host operating systems. The first
GitHub Actions run failed before job creation due malformed YAML in a `run:`
command. That syntax and a shellcheck warning are fixed, and actionlint passes;
the next push will trigger a new hosted run.

### Linux x86_64 CPU follow-up

An initial disposable Linux x86_64 install exposed that the generic PyPI PyTorch
wheel pulls CUDA runtime packages even on a CPU-only CI runner. That install was
stopped before completion and the CI job was changed to install the official
CPU-only wheel. The same clean Linux run also found that the WAV reader needs
SciPy, which was previously available only through another optional extra. SciPy
is now a direct member of `inference-transformers` and is explicitly installed
in the CPU CI job. This correction was added to `uv.lock`. A clean Linux x86_64
container run then passed with PyTorch `2.16.0+cpu`, Transformers `5.27.1`, SciPy
`1.17.1`, and CUDA unavailable. All **8** runtime/adapter contract tests passed.
Docker ran the amd64 image under emulation on Apple Silicon; this is not a native
Ubuntu runner or Linux model-inference result. The container was removed after
testing, and no model files were present.

## GitHub publication verification (2026-12-29)

- Re-ran the portable suite: **90 passed, 11 skipped**. The skips are six tests
  that require PostgreSQL when run through the default suite and five opt-in
  native model checks. Ran those separately: PostgreSQL **8 passed**, Alembic
  reported no schema drift, and all five actual native model checks passed.
- Latest isolated native measurements from the publication regression run:
  Whisper Small 2,212.2 ms / 558,940,160 B; African Voices Naija Small
  1,603.1 ms / 717,438,976 B; Qwen3.5-2B 6,934.0 ms / 846,528,512 B;
  MedGemma 1.5 4B 6,666.2 ms / 1,944,813,568 B; E5 query 3,250.1 ms /
  949,796,864 B and passage 78.6 ms / 953,319,424 B. Inputs were synthetic;
  each model ran in a fresh process and passed output and unload assertions.
- Ruff, `uv lock --check`, frontend production build and Playwright **8/8**
  desktop/mobile browser tests passed. Playwright used explicit mock inference.
  Four synthetic screenshots were copied into `docs/assets/screenshots/` for
  the README.
- Static built-in demo credentials and the example database password were
  removed from current source/configuration. Unit and browser tests now use
  generated credentials. GitHub Actions masks its per-run credentials, pins
  setup-python by full commit SHA, and does not upload a browser report.
- The repository contains no configured Git remote, so hosted Actions were not
  triggered. No model weights or facility source dataset were added to Git.
- Rewrote the local history and pruned old refs/reflogs. Scanning all reachable
  commits found no credential-bearing database URLs, old static demo credentials,
  Hugging Face/GitHub/AWS token patterns, private key headers, JWT-like tokens,
  `.env` files, model weights or dataset files.
- The final checkpoint is committed locally on `main`, with a clean working tree
  and no Git remote. GitHub Actions has not run. No repository-wide source
  license has been selected; the README records that as a publication decision.
  No push or public deployment occurred.

## Final README, screenshots, and regression checkpoint (2026-12-29)

- Refreshed the public README and captured five synthetic-only desktop views at
  `docs/images/`: patient welcome, multimodal intake, assessment summary,
  facility map, and professional dashboard. The facility screenshot uses the
  local fictional map data; external map tiles were blocked for the capture.
- Portable Pytest: **91 passed, 11 skipped** (six PostgreSQL and five opt-in
  native model tests). Ruff, `uv lock --check`, and the frontend production
  build passed.
- PostgreSQL integration: **8 passed** after migrations on a separate temporary
  Compose project. Alembic reported no schema drift. The old project database
  volume was preserved after detecting that its existing password differs from
  the newly generated ignored `.env`; no attempt was made to reset it.
- Playwright: **8/8 passed** in desktop and mobile Chrome, using mock AI,
  synthetic patient input, fictional facilities, and one-off credentials. The
  temporary SQLite data, credentials, servers, and test database volume were
  removed after the run. Browser screenshots required running installed Chrome
  outside the sandbox because sandbox restrictions prevented Chrome from
  launching.
- All previously verified native model checks and their actual inference
  metrics remain as listed above and in `docs/models.md`. They are separate from
  this mocked browser run. No model, dataset, or dependency was downloaded in
  this checkpoint.
- History secret-pattern scan checked 26 reachable commits and found zero
  matches. No author metadata was rewritten during this checkpoint. The working
  tree still needs the final local publication checkpoint commit. GitHub-hosted
  CI has not run because no remote is configured.
- A fresh temporary copy of the committed repository passed `uv sync --locked`,
  `npm ci`, and `npm run build` using the existing Python 3.11 interpreter.
  Offline reproduction could not use one uncached Python wheel, so the successful
  check used normal package registries. No model or system-wide software was
  installed; the temporary copy was removed.
