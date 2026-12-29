# Development progress and recovery checkpoint

Updated: 2026-12-28

## Completed tasks

- Stage 1 backend foundation is present: uv project pinned to Python 3.11,
  FastAPI health/status API, environment settings, PostgreSQL SQLAlchemy
  engine/session configuration, docs and ignore rules.
- Git repository initialized locally; no remote configured and nothing pushed.
- Verified checkpoint commit created: `dc6600b`
  (`chore: checkpoint backend foundation and recovery plan`).
- Stage 2 verified local commit created: `abaa7c4`
  (`feat: add synthetic patient intake and evidence APIs`).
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

- None within approved model follow-through M6.1–M6.6. The MedGemma conversion
  is cached and verified; Metal inference remains unavailable in this session.

## Pending tasks

- Stage 3 S3.1–S3.3 completed: official cards, licenses, repository revisions,
  artifact sizes and runtime options reviewed; details and source links are in
  `docs/models.md`. Whisper Small and African Voices use MLX Whisper, Qwen3.5-2B
  uses MLX-LM with optional local 4-bit conversion, and MedGemma uses MLX-VLM
  after the user’s gated-term acceptance. The African Voices HEAD
  observed is `8d67396`; Whisper and Qwen revisions are pinned in the model
  review. English Whisper is downloaded and verified. `ffmpeg` is not installed
  on PATH; WAV input remains suitable during initial inference checks.
- Stage 3 S3.4 completed: added the `inference-mlx` optional extra and updated
  `uv.lock` using the existing Python 3.11 `.venv`; core dependencies remain
  separate. Installed MLX 0.33.0, MLX-LM 0.32.2, MLX-VLM 0.8.6 and MLX-Whisper
  0.4.3 plus their dependencies into `.venv`; no model weights were fetched.
  Resolution brought Transformers 5.27.1 and PyTorch 2.16.0 transitively
  (PyTorch wheel 125 MB), along with other optional support packages. No system
  software was installed. A read-only import attempt failed with MLX reporting
  “No Metal device available” in this headless/sandboxed execution session, so
  GPU inference remains unverified here. Runtime package details are documented
  in `docs/models.md`.
- Stage 3 S3.5 completed: added Pydantic-validated contracts and protocols for
  speech, language extraction, vision and embeddings, with deterministic mock
  providers. Transcript results remain raw and separate from future patient
  corrections; language facts carry exact source text, offsets and evidence IDs;
  vision results reject diagnostic/severity wording. Six focused tests and Ruff
  passed. Files: `backend/app/services/multimodal/contracts.py`, `mock.py`, and
  `tests/test_multimodal_contracts.py`.
- Stage 3 S3.6 completed: added lazy provider registration/loading, a global
  sequential inference lock, bounded async calls, sanitized failures, explicit
  unload/unload-all and latency/process-peak-memory measurements. Ten focused
  tests and Ruff passed across S3.5–S3.6. Files include
  `backend/app/services/multimodal/manager.py` and
  `tests/test_model_manager.py`.
- Stage 3 S3.7 completed: added local MLX adapters for English Whisper Small,
  African Voices Pidgin Whisper Small, Qwen3.5-2B and gated MedGemma 1.5 4B.
  Speech routing selects by `en`/`pcm`; patient corrections are returned
  separately from ASR output. Qwen extraction parses JSON and validates source
  spans. Vision output validation rejects diagnostic/severity wording. MLX
  imports and model loading are lazy, and adapters require local paths to avoid
  implicit Hub downloads. Four adapter tests and Ruff passed (14 focused total).
- Stage 3 S3.8–S3.10 completed and committed as `e59e5fe`
  (`feat: add provider-independent local inference adapters`). The three public
  source checkpoints are pinned, cached and verified. The full suite passed (62,
  with two expected skips), Ruff and lock checks passed, and the local synthetic
  API flow passed. No real Metal inference is claimed.
- Stage 3 S3.8 completed: English `openai/whisper-small` was downloaded from
  revision `973afd24965f72e36ca33b3055d56a652f456b4d` to ignored `.tools/`.
  Hub cache verification checked 11 present files; five unrelated artifacts
  were intentionally omitted. Safetensors is 967 MB with local SHA-256
  `1d7734884874f1a1513ed9aa760a4f8e97aaa02fd6d93a3a85d27b2ae9ca596b`.
  See `docs/models.md` for the cache path. African Voices Naija Small was
  downloaded from full revision `8d67396f7e2ab94181eb8c63b62115b2246b8299`;
  `hf cache verify` checked four files and local SHA-256 is
  `9839fae97b82fc15d6a34f4cae6a7b48275fa243831ac93cbba789848cb04cf7`.
  Qwen3.5-2B revision `15852e8c16360a2fea060d615a32b45270f8a8fc` is downloaded;
  Hub cache verification checked 9 files, with four unrelated repository files
  omitted. Its safetensors SHA-256 is
  `aa33250c4fc64891ddfaba3a314fd9542ea371843c387178b425fbcc5ed680b1`.
  User-approved MedGemma conversion is now cached in the post-Stage 5 continuation.
  S3.9 has mock-based tests and opt-in, separately marked Qwen/MedGemma MLX smoke
  tests. Both skip unless their local converted checkpoint paths are configured.
- Stage 4 S4.1–S4.6 completed: added modality-independent evidence observations
  with source IDs, source spans, model/revision, limitations and verification
  state; deterministic late fusion normalizes aliases while retaining every raw
  observation, marks exact duplicates, detects positive/negative conflicts,
  and asks clarifying questions for unknown/unavailable/missing information.
  Twelve synthetic fusion tests passed and Ruff passed. Files:
  `backend/app/services/multimodal/fusion.py` and
  `tests/test_evidence_fusion.py`.
- Stage 4 S4.7 completed and committed as `1212d4b`
  (`feat: add structured multimodal evidence fusion`). Architecture and report
  were updated; full tests and Ruff passed at the Stage 3–5 checkpoint.
- Stage 5 S5.1 completed: added keyword ranking, optional vector similarity and
  reciprocal-rank fusion with section-level document/title/heading/version/
  license/checksum/source references. Deterministic hash vectors are explicitly
  test-only. Four retrieval tests and Ruff passed. Files:
  `backend/app/services/retrieval/search.py` and `tests/test_retrieval.py`.
- Stage 5 S5.2 completed: added `pgvector` 0.5.1, versioned source/section
  SQLAlchemy records and an Alembic migration enabling PostgreSQL’s vector
  extension with dimension-unbounded vector columns. Source URL, version,
  license, checksum and synthetic-fixture metadata are retained. PostgreSQL
  migration SQL rendered, and SQLite migration upgrade passed. No authoritative
  documents were ingested and no vector index was created because a production
  embedding model/dimension is not approved yet.
- Stage 5 S5.3–S5.4 completed: installed LangGraph 1.3.6 and the Postgres
  checkpointer 3.3.0. The graph has explicit intake validation, modality output
  validation, evidence fusion, missing-information detection, retrieval,
  clarification pause, assessment consolidation and professional-review flag
  nodes. A Postgres checkpointer uses the case UUID as its thread ID; isolated
  tests use an in-memory saver. Clarification attempts are capped at two by
  default, and resumption appends new observations. Clinical urgency remains
  `unassessed`.
- Stage 5 S5.5–S5.6 completed: added process, clarification-resume, assessment
  and case-status routes. Assessment output includes source-bearing observations,
  patient-supplied suspected categories, missing/conflicting information,
  references, a bounded evidence summary, professional-review requirement and
  unassessed urgency. No emergency or hospital action is connected.
- Stage 5 S5.7 completed: retrieval and graph/API tests cover ranking/provenance,
  multimodal conflict clarification, resumption, invalid evidence, bounded loops,
  professional review and unassessed urgency. Ten focused graph/API tests passed;
  Ruff passed.
- Stage 5 S5.8 completed: README, architecture, model review and implementation
  report distinguish implemented behavior, simulations and blockers. Full suite:
  62 passed, 2 skipped. Ruff and `uv lock --check` passed; SQLite migration
  upgrade/drift check passed; PostgreSQL offline DDL rendered. Live API
  verification on `127.0.0.1:8765` passed with synthetic data; Uvicorn was
  stopped. Final Git diff review passed; no secrets, model weights, temporary
  files or local databases were committed.
- Stage 4 tasks S4.1–S4.7: structured evidence observations, late fusion,
  conflict/missing-information handling and modality-combination tests.
- Stage 5 S5.1–S5.9 completed and committed as `9f4008f`
  (`feat: add resumable retrieval and review workflows`). This stage added hybrid
  retrieval, pgvector preparation, LangGraph
  workflow/resumption, endpoints, tests and final report.
- Post-Stage 5 authorization: the user completed Hugging Face browser device
  authentication personally. The CLI saved its token in the standard private
  Hugging Face cache; no token value was entered in chat or added to project
  files/Git. An authenticated dry run accessed MedGemma `config.json` and both
  original safetensors shards (5.0 GB and 3.6 GB). The user acknowledged the
  original model license in their account.
- Compatible MLX conversion `mlx-community/medgemma-1.5-4b-it-4bit` is pinned at
  `762746b7a72b0b68dd8fa3f9aea5dc3980674d23`. Dry run listed a 3.4 GB
  safetensors artifact plus tokenizer/processor files. The transfer first
  stalled at 145 KB; after preserving the partial cache and retrying through
  standard HTTP (`HF_HUB_DISABLE_XET=1`, one worker), it completed. `hf cache
  verify` checked all 14 files.
- Model follow-through M6.1–M6.5 completed: the user personally completed
  Hugging Face browser authentication; no credential was entered in chat or
  placed in the repository. Authenticated dry runs verified the exact source
  MedGemma revision `91850547d9f0b2fdd21aa7c5f4f3d1a8a52c243b`, including its
  config and both 5.0/3.6 GB shards. The pinned 4-bit conversion downloaded and
  verified. Added an opt-in synthetic-image MedGemma smoke test. Full suite:
  62 passed, 3 skipped; Ruff and `uv lock --check` passed. `mlx.core` failed to
  load because the session reports no Metal device, so inference is unverified.
- Model follow-through M6.6 completed and committed as `c7bceef`
  (`feat: add verified MedGemma local model path`). Updated model provenance,
  progress/report docs, README smoke-test instructions and the recovery plan.
  No credentials or model weights were committed.

## Files created or modified

- Existing Stage 1 files: `.python-version`, `.gitignore`, `.env.example`,
  `pyproject.toml`, `uv.lock`, `README.md`, `docs/architecture.md`, backend
  application/settings/database/API modules, and Stage 1 tests.
- Stage 2 files: Alembic config and initial migration; model enums/entities;
  patient/case/evidence/event schemas and routes; private storage service; SQLite
  and marked PostgreSQL tests; Pillow and multipart dependencies.
- Recovery files: `AGENTS.md`, `docs/implementation_plan.md`,
  `docs/progress.md`, and the baseline `docs/implementation_report.md`.
- Stage 3 model review: `docs/models.md` records approved model revisions,
  artifact sizes/formats, license/access status, local runtime choices, storage
  and RAM limits, safety constraints and source links.
- Stage 3 provider layer: `backend/app/services/multimodal/contracts.py`,
  `mock.py` and `adapters.py`; lifecycle: `manager.py`; focused tests are in
  `tests/test_multimodal_contracts.py`, `test_model_manager.py` and
  `test_multimodal_adapters.py`.
- Stage 4 fusion: `backend/app/services/multimodal/fusion.py` and
  `tests/test_evidence_fusion.py`.
- Stage 5 retrieval/workflow: retrieval service, LangGraph workflow, workflow
  schemas/routes, knowledge model and two migrations; tests cover retrieval,
  workflow and API resumption. Optional local Qwen smoke test is in
  `tests/test_local_model_smoke.py`.
- `frontend/.gitkeep` and `data/.gitkeep` retain planned empty directories.

## Dependencies installed

- Runtime: Alembic 1.20.1, FastAPI 0.169.0, HTTPX 0.29.0, LangGraph 1.3.6,
  langgraph-checkpoint-postgres 3.3.0, pgvector 0.5.1, Pillow 13.0.0,
  Psycopg/Psycopg binary 3.3.11, Pydantic 2.14.4, Pydantic Settings 2.16.4,
  SQLAlchemy 2.1.10, Uvicorn 0.58.0, `python-multipart` 0.0.37.
- Optional `inference-mlx` extra: MLX 0.33.0, MLX-LM 0.32.2, MLX-VLM 0.8.6,
  MLX-Whisper 0.4.3; transitive packages include Transformers 5.27.1 and PyTorch
  2.16.0. These are installed only in the project `.venv`, not system-wide.
- Development: Pytest 9.2.0 and Ruff 0.17.8.
- uv 0.14.0 and CPython 3.11.18 remain project-local under ignored `.tools/`;
  the configured `.venv` uses Python 3.11.18.

## Models downloaded

- `openai/whisper-small` revision `973afd24965f72e36ca33b3055d56a652f456b4d`:
  967 MB safetensors plus 10 needed metadata files, Hub-verified; local weight
  SHA-256 `1d7734884874f1a1513ed9aa760a4f8e97aaa02fd6d93a3a85d27b2ae9ca596b`.
- `Africanvoice/african_voices_naija_small` revision
  `8d67396f7e2ab94181eb8c63b62115b2246b8299`: 967 MB safetensors plus three
  needed metadata files, Hub-verified; local weight SHA-256
  `9839fae97b82fc15d6a34f4cae6a7b48275fa243831ac93cbba789848cb04cf7`.
- Qwen3.5-2B revision `15852e8c16360a2fea060d615a32b45270f8a8fc`: 4.55 GB
  safetensors plus eight needed metadata/index files, Hub-verified; local weight
  SHA-256 `aa33250c4fc64891ddfaba3a314fd9542ea371843c387178b425fbcc5ed680b1`.
  All cache files are under ignored `.tools/hf-cache`; no weights are tracked.
- MedGemma MLX 4-bit revision `762746b7a72b0b68dd8fa3f9aea5dc3980674d23`:
  `hf cache verify` checked all 14
  files. The 3.4 GB safetensors SHA-256 is
  `e43ccfa9407e7b940b62d8b30b5e7378a7095a674f1b757cbd2746f8cb80d0cd`.
- Hugging Face authentication was performed personally via the official browser
  device flow. The CLI token is stored outside the project; it was never entered
  in chat, logged to a file, or staged in Git.
- The original MedGemma BF16 shards were not downloaded. Authenticated dry-run
  access was verified at source revision `91850547d9f0b2fdd21aa7c5f4f3d1a8a52c243b`.

## Stage 3 model and resource notes

- Device/runtime reviewed: Apple Silicon ARM64 M5, 16 GB unified memory;
  CPython 3.11.18; 125 GiB free on the project volume at review time.
- Three model repositories are public and ungated. The user personally completed
  the Health AI Developer Foundations acceptance required for MedGemma access.
- Expected raw artifacts: each Whisper checkpoint about 967 MB; Qwen3.5-2B
  repository about 4.57 GB; MedGemma source about 8.6 GB or gated 4-bit MLX
  conversion about 3.4 GB. These are file sizes, not peak runtime memory.
- Inference must load sequentially and unload after use on this 16 GB device.
  Qwen should use a local 4-bit conversion if its schema extraction quality is
  acceptable. The converted copy needs additional temporary disk space.

## Tests and checks

- Stage 1 Pytest: 4 passed.
- Stage 2 Pytest: 26 passed, 1 skipped; the optional live PostgreSQL connection
  test skipped because `TEST_DATABASE_URL` is unset. One upstream Starlette
  deprecation warning remains for the HTTPX-based TestClient.
- Ruff: passed after formatting the generated migration.
- Stage 3 dependency resolution/install: completed for Python 3.11. An MLX import
  probe did not pass because the current headless execution environment has no
  Metal device; this does not establish that the user’s interactive Mac session
  lacks Metal, but requires a real-device smoke check before claiming inference.
- uv lock consistency and Alembic SQLite migration/drift checks: passed.
- Stage 2 live local API verification passed; Uvicorn stopped.
- Stage 3 provider contracts, manager and adapters: 14 focused tests passed;
  Ruff passed.
- Stage 4 fusion: 12 synthetic tests passed; Ruff passed.
- Full suite after Stages 3–5 implementation: 62 passed, 2 skipped. Ruff and
  `uv lock --check` passed. The optional local model test is expected to skip
  unless a converted Qwen checkpoint is explicitly provided.
- After adding the opt-in MedGemma smoke test, the default suite reported 62
  passed, 3 skipped (PostgreSQL, Qwen local model, MedGemma local model). Ruff
  and `uv lock --check` passed. MLX import failed because no Metal device is
  exposed in this headless/sandboxed execution, so real inference is unverified.

## Blockers

- None for Stage 1 or recovery documentation.
- MedGemma real inference is unverified because this session has no Metal device;
  use its mock adapter in default tests and do not claim real inference.
- The project environment does not currently have `ffmpeg` on PATH. Do not add
  system-wide software; use WAV for initial tests and evaluate a project-local
  decoder dependency for MP3/FLAC/OGG before enabling those formats for ASR.
- The current tool execution session has no accessible Metal device. Continue
  deterministic adapters and tests; request/perform a local model smoke test
  only in an environment where macOS Metal is available.

## Exact next action

The API server remains running on `127.0.0.1:8765` for Swagger inspection.
Preserve all `.tools/` caches. The historical note above is superseded by the
current checkpoint below. PostgreSQL checkpointer durability still needs a
PostgreSQL service before it can be claimed.

## Current checkpoint — native inference complete

Updated: 2026-12-28 (authoritative checkpoint; supersedes earlier pending notes
above that describe Metal inference as unverified).

### Completed tasks

- Confirmed the host is Apple Silicon ARM64 M5 with a 10-core GPU and the host
  reports `Metal: Supported`. MLX import in the managed sandbox failed with “No
  Metal device available”; approved outside-sandbox execution successfully used
  Metal. No system software was installed.
- Converted both cached pinned Whisper source checkpoints using the official
  MLX Whisper converter at commit `796f5b53cab69a3d48a44233ce21aae889e94a08`.
  Converted weights are ignored under `.tools/native-mlx/`. The pinned converter
  source is stored under ignored `.tools/`; no model files were downloaded for
  this verification.
- Fixed WAV input to read/resample in-process without FFmpeg; fixed Qwen chat
  formatting and deterministic sampler integration; fixed MedGemma image chat
  formatting and the visual-only JSON prompt. Mock adapters stay importable
  without Metal.
- Ran each approved checkpoint in a fresh process outside the sandbox with
  synthetic input. All four passed structured output checks and provider unload:

  | Model | Latency | Peak process RSS | Result |
  |---|---:|---:|---|
  | Whisper Small | 1,524.6 ms | 794,361,856 bytes | Pass |
  | African Voices Naija Small | 1,173.7 ms | 763,691,008 bytes | Pass |
  | Qwen3.5-2B | 5,335.0 ms | 1,485,553,664 bytes | Pass |
  | MedGemma 1.5 4B, approved 4-bit MLX conversion | 6,515.6 ms | 1,777,844,224 bytes | Pass |

  Latency is manager call duration; process RSS is per-process OS high-water mark,
  not incremental model allocation. These are smoke checks, not quality or
  clinical validation. Synthetic speech was created on-device; MedGemma saw a
  generated abstract blue rectangle on gray.
- Default suite: 62 passed, 5 skipped (PostgreSQL plus four opt-in native model
  checks). Ruff passed. `UV_CACHE_DIR=.tools/cache UV_PYTHON_INSTALL_DIR=.tools/python
  .tools/uv/bin/uv lock --check` passed.
- Updated `docs/implementation_report.md`, `docs/models.md` and this checkpoint.
  `docs/implementation_plan.md` now records M6.7–M6.9 as complete.

### Currently active task

- None. Stages 2–5 and native model follow-through M6.1–M6.9 are complete.

### Remaining tasks outside completed Stages 2–5

- Implement the React/TypeScript responsive multilingual frontend.
- Provision PostgreSQL/PostGIS and verify live migrations, pgvector retrieval and
  durable Postgres LangGraph checkpoint/resumption.
- Select licensed authoritative health content and a production embedding model
  and vector dimension; ingest and evaluate retrieval sources.
- Implement facility data/navigation with OpenStreetMap/OSRM, simulated referral
  and professional notification coordination, and SSE as approved.
- Add Docker Compose/GitHub Actions and deployment-grade authentication,
  authorization and retention controls.
- Validate quality and language performance under an approved professional
  review protocol. Current synthetic native checks make no clinical-quality
  claim. MP3/FLAC/Ogg ASR needs an approved decoder path; FFmpeg was not installed.

### Files created or modified in this checkpoint

- Modified: `backend/app/services/multimodal/adapters.py`,
  `tests/test_local_model_smoke.py`, `docs/implementation_report.md`,
  `docs/models.md`, `docs/implementation_plan.md`, `docs/progress.md`.
- Created: `scripts/native_model_smoke.py`.
- Local ignored artifacts: official converter source and both Whisper MLX
  conversions in `.tools/`; all cached models remain under ignored `.tools/`.

### Dependencies installed

- No dependencies or system software were installed during native verification.
- Previously approved project `.venv` remains unchanged: MLX 0.33.0,
  MLX-LM 0.32.2, MLX-VLM 0.8.6, MLX-Whisper 0.4.3 and existing project deps.

### Models downloaded

- None during this checkpoint. Existing pinned Whisper, African Voices, Qwen and
  MedGemma 4-bit cache artifacts were reused.

### Tests and checks

- Actual native inference: four model-specific smoke tests passed, each in its
  own process; latency/RSS and unloads recorded above.
- Mock/default suite: 62 passed, 5 skipped. The four local model tests remain
  opt-in and separate from mocked tests.
- Ruff: passed. uv lock check: passed. No live PostgreSQL service was available.

### Blockers

- None for approved Stages 2–5 or native M6.1–M6.9. External product completion
  still depends on PostgreSQL/PostGIS, authoritative data, user-facing frontend
  and other future work listed above.

### Exact next action

- Stage 6 is complete and checkpointed next. Start Stage 7 S7.1 by replacing the
  legacy provisional-urgency enum with the requested distinct clinical urgency
  levels and migrate/audit existing synthetic records safely.

## Stage 6 completion checkpoint

Updated: 2026-12-28. Stage 6–9 tasks are now in the canonical plan.

- Completed: verified starting commit `106504b`, clean tree, recovery docs,
  existing architecture and model interfaces. Docker CLI/Compose/Docker Desktop
  already exist; daemon access requires unsandboxed local execution, not an
  installation. Standard postgis/postgis 17-3.5 manifest is amd64 only. The
  selected Wodby Postgres 17 PostGIS image has linux/arm64 and linux/amd64
  manifests; pinned ARM64 digest recorded above.
- Completed: reviewed E5 model card. `intfloat/multilingual-e5-small` is MIT,
  384-dimensional, requires `query:`/`passage:` prefixes, attention-mask mean
  pooling and L2 normalization, and truncates at 512 tokens.
- Completed: S6.1–S6.8. Docker image and selected E5 model files were downloaded
  to the local Docker and ignored Hugging Face caches; no system-wide app was
  installed. The app image does not include or run Metal inference.
- Host Docker API, image pulls/builds, and database startup need unsandboxed
  access; the sandbox's Docker socket request is denied. The Docker Desktop app
  is already installed and the daemon responded to an escalated read-only check.
- The user-requested Swagger server was confirmed reachable at
  `127.0.0.1:8765`; preserve it while using database port `127.0.0.1:5432`.
- S6.1–S6.3 in progress: added Compose with pinned Wodby ARM64 image, loopback
  port, health check and persistent named volume. Docker Desktop pulled/started
  it as native `linux/arm64`; PostgreSQL 17.12/PostGIS 3.5.7/pgvector 0.8.6 is
  healthy. Added Alembic migration to enable PostGIS and constrain E5 vectors to
  `vector(384)`. `alembic upgrade head` passed. First drift check surfaced the
  PostGIS extension table `spatial_ref_sys`; Alembic now excludes only known
  extension-owned catalog tables and the live Postgres `alembic check` passes.
- Completed S6.6: added optional local Torch/Transformers dependency group,
  E5 provider with MPS/CPU choice, correct prefixing, masked mean pooling,
  384-dimension validation, L2 normalization, and unload. Extended
  `EmbeddingInput.task`; query retrieval explicitly asks for `query:`. Added
  PostgreSQL vector repository and unit/integration/smoke test scaffolds.
- The E5 download completed at its pinned revision. Its ignored local cache
  remains available for development.
- S6.3–S6.5 completed: Alembic upgraded the Compose database to head and its
  live drift check passed. Confirmed the image is `linux/arm64`, PostgreSQL is
  17.12/aarch64, PostGIS 3.5.7, pgvector 0.8.6 and the persisted embedding type
  has dimension 384. Five PostgreSQL integration checks passed, including a
  synthetic PostGIS nearest-point query, pgvector cosine ranking and recovery of
  a LangGraph checkpoint through a fresh PostgresSaver instance.
- S6.6–S6.7 completed: downloaded six selected files of the public MIT E5 model
  at revision `614241f622f53c4eeff9890bdc4f31cfecc418b3` (470,641,600 byte
  safetensors); `hf cache verify` checked all six present files. Local MPS
  inference returned normalized 384-dimensional query and passage embeddings.
  Cold query/load took 4,671.5 ms, warm passage 75.5 ms, process peak RSS
  799,424,512 bytes. With synthetic text, E5-backed hybrid retrieval ranked the
  relevant wrist passage first. No source health documents were downloaded or
  ingested.
- S6.8 verified: default suite 64 passed, 8 skipped; all 5 PostgreSQL
  integration tests passed against the loopback-only Compose database when run
  outside the sandbox; Alembic drift check, Ruff and `uv lock --check` passed.
  Stage 6 is ready for its local commit.

## Current development checkpoint

Updated: 2026-12-28. Stage 6 commit `0c2cf2d`, Stage 7 commit `18e1d6a`, Stage 8 commit `4cf990b`, and Stage 9 checkpoint `9e5a7db` are recorded. Stage 9 browser review was pending and is now being addressed in Stage 10.

### Completed

- Stage 6: persistent ARM64 PostgreSQL/PostGIS/pgvector, live migrations,
  spatial/vector checks, LangGraph checkpoint reopen, E5 MPS inference/retrieval.
- Stage 7: separate clinical urgency schema, versioned no-rule protocol and
  clinician trace, fictional facility model/import/seed, PostGIS matching, and
  synthetic-only routing.
- Stage 8: local demo patient/reviewer/facility auth, consent, separate referral
  and patient journey states, facility search/inbox and professional detail,
  private evidence content, clinician review, transactional outbox, persistent
  simulated notifications, scoped SSE replay, audit events and synthetic urgent
  alerts with emergency advice.
- Stage 9 source: Vite/React/TypeScript package, patient and professional portals,
  typed API, English/Pidgin selection, text/audio/image intake, manual transcript
  correction, clarification, summary, Leaflet map/matching, referral tracking,
  professional queue/details/evidence/review/milestones, SSE panel, responsive
  styling and local demo login. Dependencies are installed and the production
  TypeScript/Vite build passes.

### Currently active task

- Stage 10 S10.1: add project-local Playwright browser tests. Existing Chrome
  159.0.8154.113 is available, so no browser binary download is needed. Added
  `@playwright/test` locally; installation added four packages and npm reported
  zero vulnerabilities. Browser tests and the full-stack flow are pending.

### Pending tasks

- Complete manual browser review of the patient and professional portals,
  responsive breakpoints, keyboard/accessibility behavior, browser media capture
  and visible failure states. Fix and re-run the frontend build if needed.
- Stage 9 S9.6 documentation is updated and verified; create the local
  checkpoint after the final checks below.
- Stage 10 S10.2–S10.10: portal/browser verification, actual multimodal inference,
  CI, security review, Compose and GRID3 integration/licensing review.
- Registry data remains a manual permitted CSV input; none was downloaded.

### Files created or modified in Stages 7–9

- Stage 7: `backend/app/models/facility.py`, triage/facility services, migration
  `b8da0fa2791c_clinical_urgency_and_facility_support.py`, synthetic facility
  seed script and tests.
- Stage 8: `backend/app/core/auth.py`, `backend/app/models/referral.py`,
  `backend/app/schemas/referral.py`, referral lifecycle service, migration
  `0e6d1e2a6f34_referrals_consent_outbox_and_journey.py`, API/security/CORS
  changes and referral/PostgreSQL tests.
- Stage 9: `frontend/package.json`, TypeScript/Vite config and app source,
  accessible responsive styles and typed API client.
- Updated README, AGENTS, architecture, implementation plan/report, progress,
  `.env.example`, `.gitignore` and API tests.

### Dependencies, models, tests and blockers

- Node.js 26.15.1 and npm 11.21.3 were installed via Homebrew after user
  approval. `npm install` added 73 frontend packages, with zero audit
  vulnerabilities. Python and model installations were unchanged in Stage 9;
  no model or registry data was downloaded in Stage 9. Stage 10 added only the
  local Playwright test dependency; GRID3 v3.0 is public source data and contains
  no patient information.
- Current Stage 10 test results and limitations are in the completion checkpoint
  below. Both requested inspection servers remain on loopback.

### Exact next action

- No Stage 10 implementation tasks remain. Keep both local servers running at
  `http://127.0.0.1:5173` and `http://127.0.0.1:8765/docs` for inspection.

## Stage 10 completion checkpoint

Updated: 2026-12-28. Stages 1–10 are complete. Local Stage 10 commits include
`2890723` (browser/native/CI foundation) and `dc596cf` (resumable GRID3 fetch);
`1e3c594` (verified GRID3 import and Stage 10 completion).

### Completed

- Playwright is a project-local frontend dependency (`@playwright/test`), with
  installed Chrome channel and desktop/mobile viewport projects. No browser
  binary was downloaded. The complete synthetic patient → clinician → facility
  journey, accessible failed-request state, and delayed submission/loading state
  passed: 6 browser tests across desktop and mobile. Screenshots are in ignored
  `frontend/test-results/`.
- The six-test suite passed against both the PostgreSQL-backed local app and an
  isolated SQLite setup matching CI. The first SQLite attempt failed because
  its alternate Vite port was not on the API's hard-coded CORS list; CORS is now
  configurable through `CORS_ALLOWED_ORIGINS`, retains the two loopback defaults,
  and both paths pass.
- Browser tests verified language selection, complaint, generated audio/image
  upload, patient transcript correction, follow-up, professional review,
  fictional facility match, simulated notification, acceptance, en-route,
  arrival and admission. Patient and professional portals observed scoped SSE
  updates. Cross-role requests returned 403; simulated intake request failure
  was announced in an accessible alert. No browser page errors or mobile
  horizontal overflow were observed.
- Actual native multimodal synthetic workflow passed using cached Whisper Small,
  Qwen3.5-2B and MedGemma 1.5 4B. Structured evidence from audio, corrected text
  and image was fused and passed through follow-up/resumption to
  `ready_for_professional_review`; urgency remained `unassessed`. Latencies were
  1308.5 ms, 6871.8 ms and 13639.6 ms. Process peak RSS was cumulative: 789463040
  bytes after Whisper and 1875836928 bytes after Qwen/MedGemma. These actual
  model metrics are distinct from mocked API/browser tests.
- `.github/workflows/ci.yml` covers Python 3.11 locked sync, Pytest, Ruff,
  frontend npm CI/build and Playwright on macOS. `scripts/init_browser_test_db.py`
  initializes isolated SQLite browser data without model downloads or Docker.
- Compose reported its pinned ARM64 PostgreSQL 17/PostGIS/pgvector service
  healthy on loopback. Alembic upgrade and fictional facility seed succeeded.
  Metal inference is documented as host-only; it is unavailable inside Linux
  Compose containers.
- Full Python suite: 80 passed, 11 optional skips. Ruff, `uv lock --check`,
  and Vite production build passed. A sandbox-only Chrome attempt failed at
  process management; rerunning with approved local execution passed all 6.

### Currently active task

- None. The download, checksum/schema review, attribution, import and both test
  paths are complete.

### Pending tasks

- Stage 11 is active; see its checkpoint below. Keep app inspection on
  `127.0.0.1:5173` and Swagger at `127.0.0.1:8765/docs`.

### Files created or modified in Stage 10

- Added `.github/workflows/ci.yml`, `frontend/e2e/portals.spec.ts`,
  `frontend/playwright.config.ts`, `scripts/init_browser_test_db.py`, and
  `scripts/native_multimodal_workflow.py`,
  `scripts/download_grid3_ranges.py`, `scripts/import_grid3_facilities.py`,
  and `docs/facility_data.md`.
- Modified `.gitignore`, frontend `package.json`/lock and SSE UI handling;
  backend CORS settings, notification lifecycle/API, facility import service,
  approved MedGemma adapter revision, and synthetic/unit/PostgreSQL tests;
  `.env.example`, README, `AGENTS.md`, implementation plan, report and progress.

### Dependencies installed

- `@playwright/test` and three transitive npm packages were added by npm; npm
  reported zero vulnerabilities at install. Google Chrome was already installed,
  so Playwright did not download a browser. Python dependencies/model caches are
  unchanged in Stage 10.

### Tests passed or failed

- Passed: 80 Python tests, 11 optional skips; Ruff; `uv lock --check`; frontend
  production build; 6 Playwright tests against PostgreSQL and 6 against SQLite;
  actual native multimodal model workflow; Compose health, migrations, fixture
  seed, final 8 PostgreSQL integration tests and Alembic drift check.
- Failed attempt: sandbox-denied Chrome process management and Docker socket
  access. Explicit local execution succeeded afterward; no product defect was
  indicated by the sandbox failure.
- Live PostgreSQL integration passed 8/8 and `alembic check` reported no new
  upgrade operations. The first integration attempt failed because a radius test
  assumed an empty facilities table; it now correctly asserts that its own near
  fixture is included and its distant fixture is excluded when idempotent demo
  facilities are present.

### Models downloaded

- None during Stage 10. The actual multimodal workflow reused already verified,
  ignored Whisper, Qwen and MedGemma model caches.
- Public GRID3 v3.0 facility data (not a model) was fetched into ignored
  `.tools/datasets/`, checksum-verified and imported. It contains no patient data.

### Blockers

- None for Stage 10. Production authentication, clinical validation, real-time
  facility verification and any public deployment remain outside this research
  prototype's approved scope.

### Final checkpoint state

- Latest full suite: 80 passed, 11 skipped. Ruff, `uv lock --check`, frontend
  build and all 6 Playwright desktop/mobile cases passed. Live PostgreSQL tests
  passed 8/8, Alembic drift check passed, Compose is healthy, migration and
  fixture seed succeeded. Local API health/status, Swagger and frontend returned
  successfully on loopback. Both app servers remain running for inspection.
- Review found no credential-shaped strings in tracked project files. `.env`,
  model weights, caches, generated uploads, screenshots, Playwright reports and
  the GRID3 GeoPackage are excluded from Git.
- GitHub Action references are explicit; checkout, setup-uv and setup-node use
  immutable commit pins. The macos-15 runner image lists Google
  Chrome, so browser CI needs no Playwright browser download.
- The workflow was configured but not dispatched to GitHub; the repository has
  no remote and nothing was pushed. Its backend, build and SQLite browser paths
  were run locally.
- GRID3 v3.0 hash `db66a5536009c8fc39b30b25b80fd7b99e9f54d8baba40f9f29a005e839f81bd`;
  41,778 source records, 35,773 imported, 6,004 missing-coordinate rows and one
  duplicate identifier skipped. Re-running the importer left exactly 35,773
  source records. All 35,773 remain non-simulated source records with unknown
  availability/capabilities across 24 areas (23 states plus FCT). See
  `docs/facility_data.md` for mapping, attribution and limitations.

## Stage 11 checkpoint — patient-centered redesign

### Completed tasks

- Implemented guest sessions with expiring/revocable HttpOnly cookies, stored
  token digests, case ownership, optional patient details, and session recovery.
- Implemented natural-language and mixed-modality intake, language resources,
  accessible front/back body-region selection with laterality, original SVG body
  illustrations, upload previews/removal, audio recording/transcript correction,
  patient-friendly summaries and provisional evidence provenance.
- Connected local ASR, Qwen and MedGemma in sequential inference with explicit
  mock mode and no local-to-mock fallback. Five approved model smoke checks ran
  independently with synthetic inputs; a separate actual Pidgin audio+text+image
  API workflow passed using African Voices, Qwen and MedGemma.
- Implemented consented device/manual/map location choices, PostGIS proximity
  search, simulated OSRM restrictions, patient/clinician/facility referral flow,
  audit and live portal updates. No real hospital was contacted.
- Verified GRID3 v4 CC BY 4.0 source, checksum, 70,235-record count and all
  36 states plus FCT. Imported 58,529 records with usable location fields;
  skipped 11,706 without usable spatial/source fields. Existing 35,773 v3 rows
  remain preserved; matching now prefers v4 when present.
- Ran desktop/mobile Chrome mock journeys, saved screenshots, applied the Stage
  11 PostgreSQL migration and passed Alembic drift and live PostgreSQL checks.

### Currently active task

- None. Implementation and automated verification are complete. API and frontend
  are running on loopback; API status reports `inference_mode: local`.

### Pending tasks / manual limitations

- A Nigerian Pidgin native speaker must review the translations and terminology.
- Actual Safari and iOS microphone/camera permission, codec, and upload behavior
  still requires device/browser testing. Automated browser coverage used Chrome.
- OSM map tiles require internet; manual coordinates work without tiles. Facility
  availability and clinical capabilities remain unknown. No clinical triage rules
  or authoritative guidance corpus are loaded.

### Files created or modified in this final continuation

- `scripts/download_grid3_v4.py` and `scripts/import_grid3_v4.py`; ignored source
  download at `.tools/datasets/GRID3_NGA_health_facilities_v4_0.geojson`.
- GRID3 v4 JSON importer and v4-preferred matching in
  `backend/app/services/referral/facilities.py`, with synthetic importer/search
  tests in `tests/test_facility_import.py` and `tests/test_facility_matching.py`.
- Original body illustrations and responsive styles in `frontend/src/App.tsx`
  and `frontend/src/styles.css`; accessible illustration assertions in
  `frontend/e2e/portals.spec.ts`.
- Updated `docs/facility_data.md`, implementation plan/report, README and this
  progress checkpoint. No dependency was installed and no AI model was downloaded.

### Verification results

- Default suite: **90 passed, 11 skipped**. Ruff passed. Full lock check and
  frontend production build passed after the final illustration change.
- Live PostgreSQL suite: **8 passed**. `alembic upgrade head` completed and
  `alembic check` reported no upgrade operations. Compose DB is healthy.
- Playwright: the complete synthetic patient/clinician/facility journey, errors
  and pending state passed in desktop and mobile Chrome. Final run includes
  accessible front/back illustration assertions; six tests total.
- Native model smoke (one model per process; measured inference latency and
  process peak RSS): Whisper Small 1,699.1 ms / 736,608,256 B; African Voices
  Naija Small 1,471.6 ms / 681,820,160 B; Qwen3.5-2B 6,608.0 ms / 819,773,440 B;
  MedGemma 1.5 4B 7,090.6 ms / 1,294,745,600 B; E5 query 3,418.8 ms and passage
  58.4 ms / 943,636,480 B. All returned validated output and unloaded.
- Separate actual Pidgin multimodal API workflow passed in 46,630.3 ms with
  African Voices Naija Small, Qwen3.5-2B and MedGemma 1.5 4B; it produced six
  evidence records and seven structured observations from synthetic inputs.
- Mocked Playwright outputs are distinct from actual native model results.
  Screenshot images and downloaded source records remain ignored local files.

### Dependencies, models, blockers and exact next action

- Dependencies installed in this continuation: **none**. AI model downloads in
  this continuation: **none**. Existing approved cached checkpoints were reused.
- Outstanding blockers are manual: native-speaker Pidgin review and actual
  Safari/iOS media testing. No automatic or system-level security change was
  made.
- Exact next action: have a Nigerian Pidgin speaker review the language resources
  and manually verify Safari/iOS microphone/camera behavior. Then update the
  corresponding manual-review items in `docs/implementation_plan.md` and this
  checkpoint. Current verified local endpoints remain at `127.0.0.1:5173`,
  `127.0.0.1:8765` and Swagger at `127.0.0.1:8765/docs`.

## Guest onboarding required fields update

- Name is now required and trimmed before session creation. Age requires a
  deliberate choice among the available ranges or “Prefer not to answer”; the
  no-answer choice is represented as a null age group after explicit selection.
- The frontend blocks incomplete submission and gives an accessible validation
  message. The API also rejects blank/missing names and a missing age choice.
- Updated the existing browser journey labels/selections and API fixture payloads.
  No automated test suite was run for this UI/API validation change.
- Files modified: `frontend/src/App.tsx`, `frontend/e2e/portals.spec.ts`,
  `backend/app/api/routes.py`, `tests/test_api.py`, `AGENTS.md`, `README.md`,
  `docs/implementation_plan.md`, `docs/implementation_report.md` and this file.
- Dependencies and models added: none.
- Active task: none. FastAPI was restarted with the updated route in local
  inference mode; API health and status and the Vite landing route responded on
  loopback. No test suite was run for this focused validation change.
- Exact next action: refresh `http://127.0.0.1:5173` and verify onboarding asks
  for a name plus an age choice, including “Prefer not to answer.”

## Adult age-range expansion

- Replaced the broad adult choice with 18–29, 30–39, 40–49, 50–59 and 60–69,
  plus a separate 70-or-older choice. Under-13, 13–17 and explicit prefer-not-to-
  answer remain available. Legacy `adult` and `older_adult` values stay readable.
- Expanded `AgeGroup`, the guest-session API allowlist and the database check
  constraint. Applied Alembic revision `a71c9f24b650` to local PostgreSQL.
- Updated the existing Playwright fixture to select `age_30_39`. No test suite was
  run for this age-range change.
- Files modified: `backend/app/models/enums.py`, `backend/app/api/routes.py`,
  `frontend/src/App.tsx`, `frontend/e2e/portals.spec.ts`, migration
  `a71c9f24b650`, README, AGENTS.md, implementation plan/report and this file.
- Dependencies/models added: none. Active task: none. FastAPI health/status and
  the Vite route responded after restart; the API remains in local inference
  mode. Exact next action: refresh `http://127.0.0.1:5173` to see the updated
  choices.

## GitHub publication preparation (checkpoint update)

### Completed

- Replaced the README with current project scope, architecture diagram, stack,
  patient/professional workflow, safety limits, model measurements, attribution,
  setup and test instructions. Added five desktop screenshots from the
  synthetic mock-mode Playwright journey at `docs/images/`.
- Removed built-in patient and professional bearer credentials from runtime,
  frontend, sample environment, tests and CI source. Automated tests now generate
  random process-local credentials; CI masks generated credentials. PostgreSQL
  Compose no longer has a sample-password fallback. Default local storage uses
  ignored SQLite under `.tools/`.
- Added ignores for downloaded dataset formats and local SQLite files. Pinned
  `actions/setup-python` by immutable commit and removed browser-report upload.
- Verification before this checkpoint update: Pytest **90 passed, 11 optional
  tests skipped**;
  PostgreSQL integration **8 passed**; Alembic detected no upgrade operations;
  Ruff and `uv lock --check` passed; frontend production build passed; Playwright
  passed **8/8** desktop/mobile synthetic browser tests, including the blank
  professional-credential login check.
- Ran all five cached native model tests outside the sandbox. Whisper English,
  African Voices Naija, Qwen3.5-2B, MedGemma 1.5 4B and multilingual E5 all passed
  structured-output and unload checks. Latest latency/RSS are recorded in
  `docs/models.md` and the README. No model or dependency was downloaded or
  installed during this continuation.
- The PostgreSQL password was only read into memory for the integration command;
  command output redacted it. Temporary SQLite test data and temporary servers
  were removed after browser verification. The user-facing development servers
  remain on their existing loopback ports.
- Restarted the user-facing API from the updated source on `127.0.0.1:8765` in
  local inference mode. `/health`, `/api/v1/status`, and `/docs` each returned
  HTTP 200. The frontend Vite server remains on `127.0.0.1:5173`.

### Files and verification record

- Created `tests/auth_fixtures.py`, `tests/__init__.py`, and four committed-ready
  synthetic screenshots under `docs/assets/screenshots/`.
- Modified `README.md`, `.env.example`, `.gitignore`, `docker-compose.yml`,
  `.github/workflows/ci.yml`, backend settings/auth, frontend login and browser
  tests, test settings/fixtures, `docs/models.md`, this report/checkpoint, and
  Ruff formatting in the affected test imports and two migration files.
- Dependencies installed: **none**. Model or dataset downloads: **none**. The
  already cached approved model artifacts and pinned Whisper converter were used.
- Final checks passed: 90 portable Pytest tests; 8 PostgreSQL integration tests;
  8 desktop/mobile Playwright cases; 5 native model smoke tests; Ruff; uv lock
  check; frontend production build; PostgreSQL Alembic drift check.
- Resolved during verification: initial pytest had one stale default-DB
  assertion; the first Playwright attempts exposed the expected required-field
  test fixture, CORS, and regex-locator issues. These were corrected and the
  final runs above passed. No final test failure remains.

### Active task

None. The local publication-preparation work is committed and the post-commit
history scan is clean.

### Pending

- GitHub-hosted CI has not run because this local repository has no remote; no
  remote was added and nothing was pushed. CI can run after the user approves
  GitHub publication and configures a repository.
- Rewrote the original local history and pruned its backup refs/reflogs. The
  post-rewrite scan checked all reachable commits and found no credential-bearing
  database URLs, old static demo credentials, Hugging Face/GitHub/AWS token
  patterns, private key headers or JWT-like tokens. No `.env`, model-weight or
  dataset paths are present in reachable history. `git fsck` found no
  unreachable objects.
- No repository-wide project license has been selected. The README states this
  so model/data licenses are not mistaken for a source-code license.
- Manual project limitations remain: native-speaker Pidgin review, actual
  Safari/iOS media testing, clinical protocol validation, and independent
  facility status/capability verification.

### Publication README and screenshot refresh — 2026-12-29

- Replaced the earlier four images under `docs/assets/screenshots/` with five
  synthetic-only desktop captures under `docs/images/`: patient welcome,
  multimodal intake, assessment summary, facility map, and professional
  dashboard. The Playwright capture code is in `frontend/e2e/portals.spec.ts`.
- Added `scripts/configure_demo_credentials.py`; it creates random local
  professional portal tokens once, stores them in ignored `.env` with mode
  `0600`, and never prints the values. `tests/test_config.py` checks privacy and
  idempotence.
- Corrected the README PostgreSQL integration command so it reads the configured
  URL without shell-sourcing values that can contain spaces.
- Dependencies installed: none. Models or datasets downloaded: none. No secrets
  or patient information were added to tracked files.
- Final portable suite: **91 passed, 11 skipped** (6 PostgreSQL checks and 5
  native model checks excluded from the default run). Ruff and `uv lock --check`
  passed. Frontend production build passed. PostgreSQL integration: **8 passed**
  after migrations on a separate temporary Compose project; Alembic drift check
  passed. Playwright: **8/8 passed** in desktop/mobile Chrome using mock AI and
  synthetic data. All five requested screenshots were produced.
- A first PostgreSQL attempt found an older persistent volume password did not
  match the newly generated ignored local `.env`. That volume was preserved. The
  final integration run used an isolated project/port and its temporary volume
  was removed after verification.
- GitHub Actions remains configured but has not run on GitHub; this checkout has
  no remote. No history rewrite was performed during this checkpoint.
- A clean temporary copy of the committed tree passed `uv sync --locked`,
  `npm ci`, and `npm run build` with the existing Python 3.11 interpreter. The
  first offline attempt found an uncached wheel; the final run used normal package
  registries, installed only into the temporary copy, and removed it afterward.

### Active task

Publication preparation is locally verified. The remaining publication gate is
the owner’s decision on commit author metadata and the eventual GitHub target.

### Pending tasks and blocker

- All 26 existing commits use one local placeholder author identity. Per the
  request, this checkpoint does not rewrite author/committer history. The owner
  must provide the desired public name/email and explicitly approve a history
  rewrite before it can be corrected.
- No remote URL exists, so clone instructions necessarily show a placeholder
  and hosted CI cannot be claimed as passing. There is no selected project-level
  LICENSE file; Apache-2.0 is a recommendation in README only.
- Tests passed: portable Python 91/11, PostgreSQL 8/8, Playwright 8/8, frontend
  production build, Ruff, uv lock validation, Alembic drift, and five prior
  native-model smoke checks (documented separately). No test failure remains in
  the final runs.
- Files changed in this checkpoint: `README.md`, `frontend/e2e/portals.spec.ts`,
  `tests/test_config.py`, `scripts/configure_demo_credentials.py`, five files in
  `docs/images/`, removed four superseded screenshots from
  `docs/assets/screenshots/`, and this checkpoint.
- Exact next action: owner supplies the desired commit author name and email and
  explicitly approves rewriting the local commit metadata. After that review,
  configure the intended GitHub remote and wait for a separate explicit approval
  before any push or public deployment.

### Exact next action

- Before reuse or contribution, choose a repository-wide source license. If
  publication is approved later, configure the intended GitHub destination and
  push only after the user explicitly approves. Both local application servers
  remain on loopback; no remote is configured.

## Stage 12 platform-independent runtime checkpoint

Updated: 2026-12-29. This checkpoint supersedes earlier recovery text that
described Stage 12 as pending or Apple-only.

### Completed tasks

- Added `INFERENCE_RUNTIME=auto|mlx|transformers` and
  `INFERENCE_DEVICE=auto|cpu|cuda|mps` settings, capability discovery and
  actionable unavailable-runtime status. The PyTorch probe runs in a child
  process so a broken native wheel cannot abort the FastAPI process.
- Kept MLX optional and native Apple Silicon only. Added lazy PyTorch/Transformers
  Whisper, Qwen3.5-2B and MedGemma 1.5 4B adapters using pinned local snapshots,
  structured provider contracts and explicit unload. Existing E5 Transformers
  support covers portable embeddings. No inference path silently switches to
  mocked output.
- Split the portable `inference-transformers` optional dependency group from
  `inference-mlx`; the core backend does not import either runtime eagerly.
- Added CPU runtime/adapter contract tests and an Ubuntu Python 3.11 CPU CI job.
  Adapter tests use injected fake model/processor objects and are documented as
  contract tests, not actual-model inference. CI installs PyTorch from its
  official CPU wheel index so CPU runners do not download Linux CUDA libraries.
- A clean Linux x86_64 container exposed a missing direct SciPy dependency in
  portable WAV handling; the Mac had inherited SciPy from MLX. Added SciPy to
  `inference-transformers` and the CPU CI install. An initial generic PyPI Torch
  install was stopped when it began pulling large CUDA wheels on the CPU-only
  runner; no model weights were involved.
- Added portable API and frontend Docker build targets, dual-architecture local
  Compose configuration, an optional NVIDIA CUDA override, and idempotent
  `scripts/configure_compose_env.py`. Compose ports remain loopback-only.
- Updated README, architecture, implementation report, and this recovery file
  with host/Compose setup for macOS, Windows and Linux, resource estimates,
  model snapshot requirements and limitations.
- Chrome desktop/mobile journeys were verified in Stage 11 (8/8). Optional
  Playwright Firefox/WebKit projects are configured, but those browsers are not
  installed locally and no browser binaries were downloaded.

### Currently active task

- None. Stage 12 implementation and available local checks are complete.

### Pending tasks and verification boundaries

- Actual portable CPU Whisper inference passed outside the sandbox on this Mac,
  using the cached pinned snapshot and synthetic speech. The sandboxed PyTorch
  probe itself aborts at startup with an Xbyak error; the approved unsandboxed
  probe reports CPU and MPS available. A Linux x86_64 container CPU run also
  passed all portable runtime/adapter tests with the official CPU-only PyTorch
  wheel. CPU model inference on Linux/Windows and CUDA inference remain
  unverified; no hardware substitution or mock result is claimed.
- Windows and Linux host execution, amd64 Compose build/run, and Firefox/WebKit
  browser journeys remain unverified. The Compose file parses on this host.
- The Ubuntu CPU CI job is configured but has not run on GitHub. The host has no
  remote CI result yet for its corrected workflow; this checkpoint's initial
  push triggered a startup failure before any jobs were created.
- Portable Transformers Whisper currently accepts WAV only. A compatible
  PyTorch build may need to be selected for CUDA environments.

### Files created or modified in Stage 12

- Modified configuration/runtime: `pyproject.toml`, `uv.lock`, `.env.example`,
  backend settings, status schema/routes, MLX/embedding routing and related tests.
- Added runtime/providers: `backend/app/services/multimodal/runtime.py`,
  `backend/app/services/multimodal/transformers_adapters.py`.
- Added Compose/deployment files: `Dockerfile`, `.dockerignore`,
  `docker-compose.cuda.yml`, `frontend/Dockerfile`, `frontend/.dockerignore`,
  `frontend/nginx.conf`, `scripts/configure_compose_env.py`.
- Tests/CI/docs: `tests/test_runtime.py`,
  `tests/test_transformers_adapters.py`, updated API/config tests,
  `.github/workflows/ci.yml`, `frontend/playwright.config.ts`, `AGENTS.md`,
  `README.md`, `docs/architecture.md`, `docs/models.md`,
  `docs/implementation_plan.md`, and `docs/implementation_report.md`.

### Dependencies installed

- Added optional `inference-transformers` requirements for PyTorch, Transformers
  and Accelerate, plus SciPy for the WAV reader; E5 local inference remains in
  `embedding-local`. `uv.lock` was regenerated. No new system-wide dependency
  was installed in this stage.
- This checkout already had optional MLX and PyTorch packages from previous
  approved work; PyTorch initializes on the host outside the managed sandbox.

### Models downloaded

- None during Stage 12. Portable adapters require previously downloaded pinned
  snapshots; they set local-only loading and do not use online fallback.

### Tests and checks

- `pytest -q`: **100 passed, 11 skipped**.
- `ruff check .`: passed.
- `uv lock --check`: passed.
- `npm run build`: TypeScript and production bundle passed.
- `docker compose config --quiet` and the same command with
  `docker-compose.cuda.yml`: both passed.
- Runtime status probe safely returned `unavailable` for Transformers/MPS with
  the sandbox's PyTorch Xbyak startup failure; an approved host probe reported
  CPU and MPS available.
- Prior mocked Chrome browser journey: **8/8** desktop/mobile cases. Firefox
  and WebKit were unavailable and were not downloaded.
- Actual MLX inference remains as recorded in the prior checkpoint and
  `docs/models.md`. Actual Transformers CPU Whisper passed at 3,766 ms with
  1,568,300,597 bytes peak process RSS; it returned the synthetic sentence and
  unloaded successfully. Actual Transformers Qwen/MedGemma/CUDA inference has
  not been run.
- Clean Linux x86_64 CPU container: PyTorch `2.16.0+cpu`, Transformers `5.27.1`,
  SciPy `1.17.1`; CUDA availability false as expected; all **8** runtime/adapter
  tests passed. Docker Desktop ran the amd64 image under emulation on Apple
  Silicon. Container removed after completion; no models were present.
- The first hosted Actions run failed before creating jobs because a colon in a
  `run:` command was parsed as invalid YAML. Fixed the command and unused-shell-
  variable warning; actionlint now passes. The fix is committed locally and is
  ready for the next push-triggered CI run.

### Blockers

- Additional Transformers model verification needs a compatible PyTorch build
  and sufficient resources. CUDA tests also need a compatible NVIDIA GPU/driver.
  Firefox/WebKit verification needs those browsers already installed or separate
  approval for browser downloads.
- The Mac has no NVIDIA GPU or `nvidia-smi`; CUDA actual inference remains
  unverified and requires a compatible NVIDIA host.

### Exact next action

- Push the locally verified backend test-boundary fix and inspect the resulting
  GitHub Actions run. The project remains private. CUDA actual inference still
  needs a compatible NVIDIA host; append that result separately when available.

### Hosted CI follow-up — 2026-12-29

- The pushed workflow syntax fix started GitHub Actions run
  `52439142201` for commit `7e90387788d4d24fdea7f212bd46339dc94b9e6e`.
- Hosted results: frontend production build and synthetic Playwright browser
  journey passed; portable Linux CPU dependency/runtime verification and all
  targeted adapter contract tests passed. The backend job reported 99 passed,
  11 skipped, and one failure because the Whisper contract test called the WAV
  decoder, which imports NumPy and SciPy from the optional inference extra.
- Corrected the test boundary by injecting a deterministic decoded audio object
  into the Whisper adapter test. This keeps core CI independent of optional
  inference libraries while retaining the portable runtime job's real
  dependency checks. No application dependency or inference behavior changed.
- Local verification after the correction: `pytest -q` passed (**100 passed,
  11 skipped**) and `ruff check .` passed.
- The correction was committed and pushed as `607abc422fc924f132fa4579235fb6d754cc42fd`.
  GitHub Actions run `52439599721` completed successfully: backend tests and
  Ruff, frontend production build and synthetic browser journey, and portable
  Linux CPU runtime/adapter checks all passed. Remote `main` matched the local
  commit when verified. No additional models or dependencies were installed.

### Exact next action

- No publication-preparation action is pending. Repository is pushed to the
  private `Comfortade/community-health-ai` GitHub repository. Keep it private
  unless the user explicitly asks to change visibility. Windows/Linux host and
  CUDA actual-model inference remain unverified as documented above.
