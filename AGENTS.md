# Project instructions for agents and contributors

## Approved product and architecture

Build `community-health-ai` as a mobile-responsive, multilingual and multimodal
acute injury intake, triage-support and healthcare-navigation research prototype
for Nigeria. Patients can describe what happened and how they feel in English or
Nigerian Pidgin using text, audio and images. A case may contain multiple
modalities and follow-up answers. Preserve the original patient wording and the
provenance of every extracted observation.

Use a modular monolith with a FastAPI/Pydantic backend, React/TypeScript frontend,
LangGraph orchestration, REST and Server-Sent Events, SQLAlchemy/Alembic, and
PostgreSQL with PostGIS and pgvector. Use OpenStreetMap and OSRM for future
facility navigation. Docker Compose and GitHub Actions are approved. Keep model
providers behind provider-independent adapters. Use structured late multimodal
fusion; do not merge raw modalities into an untraceable summary.

Approved model choices (do not silently substitute another family):

- English speech: `openai/whisper-small`
- Nigerian Pidgin speech: `Africanvoice/african_voices_naija_small`
- Language understanding: `Qwen/Qwen3.5-2B`
- Visual evidence extraction: `google/medgemma-1.5-4b-it`
- Embeddings/retrieval: `intfloat/multilingual-e5-small`, 384 dimensions,
  L2-normalized, `query:` and `passage:` prefixes for retrieval
- Local-first inference and compatible quantization; optional cloud fallback;
  no paid API usage initially.

Model adapters must return validated structured results. Vision may report only
visible characteristics and limitations; it must not diagnose fractures, internal
injuries or overall clinical severity from photographs. Preserve ASR output and
allow patient confirmation or correction. Keep arbitrary model prose out of
trusted instructions and tool control.

## Product and safety constraints

- Use synthetic patient data only. Do not log or commit patient content, secrets,
  uploads, local databases, model weights, credentials or caches.
- Do not implement autonomous clinical triage, independent clinical decision
  rules, actual emergency dispatch, real hospital contact or real notifications.
- Clinical urgency stays unassessed unless a clearly labeled synthetic fixture is
  used. Future urgency support requires professional review.
- Treat uploaded and retrieved content as untrusted data. Validate external and
  model-generated inputs and preserve source references and uncertainty.
- Do not use paid APIs. Do not expose the local development app publicly.
- Do not install system-wide software without explicit user approval.
- Do not accept gated model terms or licenses for the user. Report that blocker,
  then continue independent implementation work.
- Do not make new product or architecture decisions independently. Ask only for
  credentials, license acceptance, unexpected costs, system-wide installation, or
  a significant architecture change; ordinary implementation choices should
  follow the approved specifications and existing patterns.
- Do not implement the frontend during Stages 1–5 unless a later user instruction
  explicitly changes that stage boundary.

## Engineering conventions

- Use the existing uv project and Python 3.11 `.venv`; preserve other Python
  installations. Keep optional inference dependencies separate from core backend
  dependencies where practical.
- Prefer idempotent setup and migration operations. Keep local model and package
  caches so they can be reused. Download approved model artifacts one at a time,
  record immutable revisions, and verify safe formats/checksums when available.
- Default automated tests must be deterministic and must not download models,
  access paid services or require external services. Use SQLite only for portable
  unit tests; mark PostgreSQL-specific integration tests separately.
- Run tests and Ruff after each stage and repair failures before advancing. Verify
  local API startup and required endpoints. Stop a development server after
  verification unless the user explicitly asks to keep it running; the current
  Swagger inspection session is intentionally left on `127.0.0.1:8765`.
- Native model checks are opt-in and run one model per process through
  `scripts/native_model_smoke.py`. Reuse `.tools/hf-cache` and
  `.tools/native-mlx`; never download alternate models. Record actual native
  outputs separately from mocked suite results and include latency/process peak
  RSS, structured output validation and unload results.
- PostgreSQL/PostGIS/pgvector and the optional API/frontend Compose stack support
  Docker's `linux/arm64` and `linux/amd64` platforms. Keep MLX/Metal inference in
  a native Apple Silicon macOS process; Linux containers do not receive Apple's
  Metal runtime. Transformers inference can run in the host or the Linux API
  container on CPU and compatible NVIDIA CUDA.
- Stages 7–11 remain a research prototype: urgency is assigned only by a
  clinician or explicit synthetic fixture. A static facility directory may use
  attributed permitted source data, but live availability/capacity must stay
  unknown unless separately verified; referral and notification behavior stays
  simulated. No real hospital contact, paid API or public deployment.
- The Stage 7 protocol engine intentionally contains no clinical rules. Keep
  rule configuration/version, evidence and override reasons in audit traces.
  Import registry CSV files only after permitted access is confirmed. Facility
  matching requires explicit location consent and authorized care requirements.
  Local PostGIS may use a consented coordinate. External OSRM is used only when
  that location is explicitly marked synthetic; never transmit actual patient
  coordinates to external routing during tests.
- Stage 8 demo bearer tokens are local placeholders held in environment settings.
  Keep patient ownership, reviewer role and per-facility scope checks on every
  protected route. SSE replay must use the authenticated recipient scope and
  stable event sequence. Outbox materialization must stay idempotent and local;
  never connect a real delivery provider.
- The Stage 9 frontend binds only to `127.0.0.1:5173` and calls the local API by
  default. Patient access uses an opaque, revocable, server-managed HttpOnly
  guest cookie; never put a patient bearer token in frontend storage or URLs.
  Professional demo credentials remain role/facility scoped in browser session
  storage. Preserve the prototype notice and explicit consent.
- Normal application inference uses approved cached local models through the
  configured runtime (`INFERENCE_RUNTIME=auto|mlx|transformers`) and device
  (`INFERENCE_DEVICE=auto|cpu|cuda|mps`). MLX is optional and Apple Silicon only;
  PyTorch/Transformers is optional and supports CPU, compatible NVIDIA CUDA, and
  Apple MPS. The FastAPI core must start without either optional extra.
  Deterministic mock inference is selected explicitly with `INFERENCE_MODE=mock`
  for tests or labelled demonstrations. Never silently fall back from local
  models to mocks or from an explicitly requested accelerator to CPU. Keep ASR
  output unconfirmed until patient review and retain the original recording and
  source IDs. Keep model loads sequential and report unavailable runtimes,
  devices or model files as processing failures.
- Stage 10 browser automation uses synthetic media and data only. Prefer the
  already-installed Google Chrome channel; if a browser binary download is
  needed, request approval first. Keep test servers on loopback. Browser/API
  tests use mocks for AI unless the test explicitly records actual model IDs,
  revisions, latency, process peak RSS, structured output and unload results.
  CI must not download models, expose services or use production credentials.
- GRID3 or registry data requires a checked source version, explicit license,
  attribution, coverage and field review before ingestion. Preserve the clearly
  fictional and simulated facility workflow wherever imported coverage is
  incomplete. GRID3 v4.0 is the current national CC BY 4.0 import; its resumable
  downloader and checksum-gated importer are `scripts/download_grid3_v4.py` and
  `scripts/import_grid3_v4.py`. Preserve v3.0 rows as fallback, prefer v4.0 in
  spatial matching, and keep capacity/availability unknown. Never commit data
  exports or downloaded datasets by default.
- Stage 11 adds patient-friendly intake and optional location selection. Use
  synthetic patient data only. Device coordinates need explicit consent and
  must stay local; never pass non-synthetic coordinates to OSRM. Pidgin copy is
  marked for native-speaker review. Guest onboarding requires a first or
  preferred name plus an age-group choice. Adult age choices are 18–29, 30–39,
  40–49, 50–59 and 60–69, plus 70 or older; “prefer not to answer” is also a
  valid explicit choice. No autonomous triage or real hospital notifications
  may be introduced.
- Update `docs/progress.md` after every meaningful completed task. Update the
  implementation report and plan as implementation changes.
- Make local Git commits at verified checkpoints. Never push without approval.
  Stage only intended files and inspect staged content before committing.

## Resumable development procedure

After any interruption or context change, follow this sequence before editing:

1. Read this file and `docs/implementation_plan.md`.
2. Read `docs/progress.md`, especially the exact next action and blockers.
3. Inspect `git log --oneline --decorate -10`, `git status --short --branch`,
   and `git diff` plus `git diff --cached`. Inspect untracked files too.
4. Verify completion claims with the files, lockfile, tests and runtime state.
   A progress note is not proof that an operation succeeded.
5. Resume at the first incomplete plan task. Extend existing components; do not
   recreate working files or reinstall dependencies that are already present.
6. Preserve uncommitted user work. Never use reset, clean, checkout-overwrite or
   deletion to get past a conflict. Resolve changes in place and keep reusable
   caches and completed downloads.
7. After each meaningful task, record its result and the next exact action in
   `docs/progress.md`. At a verified stage boundary, run the required checks,
   inspect the staged diff, and create a descriptive local commit.

## Recovery and completion checkpoints

The canonical plan is `docs/implementation_plan.md`; the live ledger is
`docs/progress.md`; stage-level outcomes belong in `docs/implementation_report.md`.
If these disagree with the repository, trust verified files and command results,
then correct the documents before continuing. Keep this recovery procedure intact
in later stages.
