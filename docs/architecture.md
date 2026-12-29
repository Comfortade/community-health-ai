# Architecture and implementation plan

## Product scope

Community Health AI is a mobile-responsive, multilingual, multimodal research
prototype for injury intake, provisional triage support, and healthcare navigation
in Nigeria. Use synthetic data only. It does not make autonomous clinical
decisions, dispatch emergency services, or send real notifications or referrals.
Any future urgency support must be reviewed by a qualified healthcare professional.

## Approved architecture

- **Application shape:** modular monolith with capability-based service boundaries.
- **Backend:** FastAPI and Pydantic, served through Uvicorn.
- **Frontend:** React and TypeScript, planned for a later stage; no frontend is
  implemented in Stage 1.
- **Orchestration:** LangGraph for future multi-step intake and evidence workflows.
- **Multimodal processing:** structured late fusion. Each modality produces typed
  evidence with source, model/revision and limitation metadata; fusion preserves
  raw observations and verification states rather than averaging confidence.
- **Persistence:** PostgreSQL with PostGIS for facility geography and pgvector for
  embeddings; SQLAlchemy sessions and Alembic migrations.
- **Interfaces:** REST for request/response operations and Server-Sent Events for
  future progress updates.
- **Mapping and routing:** OpenStreetMap data and OSRM routing, subject to data
  availability and local validation.
- **Development and delivery:** Docker Compose for local service orchestration and
  GitHub Actions for automated checks.
- **Model integration:** provider-independent adapters so local and optional cloud
  providers can be changed without coupling domain services to a vendor SDK.
- **Platform support:** local runtime selection between optional MLX and
  PyTorch/Transformers providers. The API core starts without either framework;
  Compose uses portable Linux images.

## Approved model strategy

- Whisper Small for English speech recognition.
- African Voices Naija Small for Nigerian Pidgin speech recognition.
- Qwen3.5-2B for language understanding.
- MedGemma 1.5 4B for visual evidence extraction.
- Local-first inference with compatible quantization; optional cloud fallback.
- Hybrid keyword and vector retrieval.
- Approved retrieval embeddings: `intfloat/multilingual-e5-small`, with
  384-dimensional L2-normalized vectors and task-specific `query:`/`passage:`
  prefixes.
- No paid API usage initially.

MLX runtimes are in the optional `inference-mlx` extra. PyTorch/Transformers
providers are in `inference-transformers`; E5 also remains available through
`embedding-local`. Runtime imports and model loading are lazy. Both providers use
the same approved model families, revisions and structured contracts. Transformers
loads only local snapshots and never fetches weights during inference. Native MLX
model checks passed on the Apple M5. A real Transformers CPU run passed for
Whisper Small with synthetic audio; actual Transformers Qwen/MedGemma and CUDA
inference remain unverified. Model outputs are evidence for review, not
diagnoses.

## Service boundaries

| Module | Responsibility |
| --- | --- |
| `services/intake` | Normalize patient-provided descriptions and maintain intake state. |
| `services/multimodal` | Define modality adapters and produce structured evidence with provenance. |
| `services/triage` | Versioned no-rules protocol boundary and explicit clinician urgency assignment. |
| `services/retrieval` | Retrieve approved guidance and facility information using keyword and vector methods. |
| `services/referral` | Permitted CSV import, synthetic-safe spatial match, simulated referrals and patient-journey transitions. |
| `services/notifications` | Persistent simulated notifications, transactional outbox and scoped SSE replay; no external recipients. |
| `db` and `models` | SQLAlchemy engine/session and persisted domain records. |
| `api` and `schemas` | Versioned HTTP contracts and validation. |
| `core` | Runtime settings and cross-cutting application configuration. |

The API layer validates requests and invokes services. Services own domain behavior
and depend on provider adapters and persistence interfaces, not specific model
vendors. The database session is request-scoped and configured from environment
settings. The API status endpoint reports whether a database URL is configured
and whether inference is in local or explicit mock mode; it does not expose
credentials or require a live database to answer health checks.

## Stage 11 patient access and inference details

Patient access is account-free. A guest session cookie carries a cryptographically
random opaque value, is `HttpOnly` and `SameSite=Strict`, expires after a
configurable interval, and is revocable. PostgreSQL stores only its SHA-256
digest. Case ownership checks bind the session to the guest patient. The API can
recover the current patient and most recent case after browser reload. Patient
tokens are never sent in a URL or stored by JavaScript. Professional demo login
remains separate and role/facility scoped.

`INFERENCE_MODE=local` is the application default. Audio is preserved as uploaded
and a browser-decoded 16 kHz mono WAV copy is stored for approved ASR. The raw
local ASR transcript is saved as unconfirmed; patient confirmation/correction is
separate text evidence. Qwen processes text evidence and MedGemma returns visible
image characteristics only. Providers unload serially. Missing runtime, model
files, invalid audio or inference timeout returns a processing error and does
not produce a mock result. Tests can explicitly set `INFERENCE_MODE=mock`; the
status response and portal banner identify this mode. E5 remains available to
the retrieval provider, but no authoritative guidance corpus has been ingested,
so patient assessment does not claim E5-backed clinical retrieval.

`INFERENCE_RUNTIME=auto` selects MLX only on native Apple Silicon when all MLX
packages are installed; otherwise it selects Transformers when its dependencies
are installed. `INFERENCE_DEVICE=auto` selects an available CUDA or MPS device
before CPU for Transformers. Explicit unavailable runtime/device choices are
reported by `/api/v1/status` and fail inference with HTTP 503; they do not turn
mock mode on. The API starts with only core dependencies, but local inference
reports an unavailable runtime until an optional inference extra is installed.

Docker Compose builds loopback-only API and frontend services plus PostgreSQL.
The API image has a core/mock target and an optional Transformers target. The
CUDA override requests NVIDIA devices from Docker and requires a compatible host
driver/runtime. MLX stays in native host macOS Python. Compose selects the
`linux/amd64` or `linux/arm64` database image for the host. Windows and macOS use
Docker Desktop; Linux uses Docker Engine. This is a local prototype stack, not a
public-deployment recipe.

Facility location sharing is explicit and separate from case-detail sharing.
PostGIS searches with a consented coordinate. OSRM is used only for a coordinate
explicitly marked synthetic; a non-synthetic location gets no external route
request. Facility capacity and availability remain unknown unless sourced and
verified. The optional body selector records patient-reported locations with
laterality and can be skipped. Original front/back SVG views accompany the
accessible text controls. GRID3 Nigeria v4.0 is imported under CC BY 4.0; v3.0
rows are preserved as fallback while matching prefers v4.0. Missing
service/capacity evidence stays unknown.

## Stage 2 implementation detail

The first persisted entities are `Patient`, `PatientCase`, `EvidenceItem`,
`Assessment` and `CaseEvent`. UUID identifiers and explicit enums are used for
workflow state, language, modality and review fields. A case stores the original
patient complaint separately from its reported injury mechanism. A newly created
case receives an assessment whose provisional urgency is `unassessed` and an
initial case event.

Text evidence is stored as original submitted text. Audio and image evidence is
stored as a generated opaque reference to a local file; API responses do not
return the filesystem reference. File bytes, extension and supported content
format are checked, configured size limits are enforced, and images are
re-encoded without their original metadata. Files are stored below the ignored
`data/uploads` directory with owner-only directory/file permissions. This is local
demonstration storage, not a production object store or complete privacy control.

Alembic migrations use the application metadata and environment-configured
PostgreSQL URL. Portable SQLite tests exercise models and routes; PostgreSQL DDL
and optional live connectivity checks are separated and marked.

## Implemented and planned data flow

1. Implemented REST intake stores synthetic patient/case records and text or
   validated audio/image file references.
2. Provider contracts route available modalities to lazy local adapters or
   deterministic mocks. Adapters return typed evidence with provenance; patient
   transcript corrections remain separate from raw ASR output.
3. Structured late fusion retains original observations, marks exact duplicates,
   detects explicit conflicts and asks about missing or unavailable information.
4. Hybrid retrieval ranks keyword results and combines vector results from local
   E5 embeddings. PostgreSQL persists 384-dimensional pgvector vectors; no
   authoritative content has been ingested.
5. The LangGraph workflow validates input and model output, fuses evidence,
   retrieves, pauses for bounded clarification and resumes by case ID. It records
   review routing and keeps urgency `unassessed`.
6. Stage 7 adds distinct urgency values, a versioned no-rules protocol boundary,
   auditable human assignment and synthetic facility matching with PostGIS and
   an injectable OSRM adapter. Stage 8 adds simulated referrals,
   journey state and outbox/SSE; Stage 9 adds the React/TypeScript portals.
   No real dispatch or external recipient is connected.
7. Stage 8 adds consent-aware simulated referral endpoints, facility-scoped
   actions, audit history and replayable SSE. No hospital or external delivery
   integration exists.

## Data and privacy boundaries

Use synthetic patient data in this prototype. Keep secrets, local databases,
downloaded weights, temporary uploads, and sensitive files out of Git. Before any
real-world data use, define consent, retention, access control, audit, security,
and regulatory requirements. This repository does not yet implement those controls.

## Implementation stages

1. **Backend foundation:** complete and locally checkpointed.
2. **Synthetic intake and persistence:** complete; local file storage and portable
   SQLite tests are available, with PostgreSQL as the application target.
3. **Model adapters and structured evidence:** adapter contracts, mocks, MLX paths
   and source model cache are implemented. All four approved models passed native
   smoke checks outside the managed sandbox.
4. **Late evidence fusion:** complete with synthetic tests for modality combinations,
   provenance, missing evidence and conflicts.
5. **Retrieval and workflow:** complete for hybrid retrieval, bounded LangGraph
   clarification/resumption and API endpoints. PostgreSQL/PostGIS/pgvector,
   durable checkpointer recovery, and local E5 embedding retrieval were verified
   with synthetic data. No authoritative guidance is ingested.
6. **Persistent infrastructure:** complete with ARM64 PostgreSQL/PostGIS/pgvector,
   durable LangGraph checkpoints and local E5 retrieval verification.
7. **Triage support and facility matching:** complete with human-set urgency,
   no invented rules, synthetic facilities and consented demo routing.
8. **Notifications and patient journey:** complete with consent-aware simulated
   referrals, facility scopes, transactional outbox and SSE replay.
9. **Patient and professional frontend:** source is implemented; Vite build and
   build verification passed with Node.js/npm. Manual browser review of layout,
   accessibility and media capture remains pending.
