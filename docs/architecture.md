# Architecture and implementation plan

## Product scope

Community Health AI is a mobile-responsive, multilingual, multimodal research
prototype for injury intake, provisional triage support, and healthcare navigation
in Nigeria. Stage 1 uses synthetic data only. It does not make autonomous clinical
decisions, dispatch emergency services, or send real notifications or referrals.
Any future urgency support must be reviewed by a qualified healthcare professional.

## Approved architecture

- **Application shape:** modular monolith with capability-based service boundaries.
- **Backend:** FastAPI and Pydantic, served through Uvicorn.
- **Frontend:** React and TypeScript, planned for a later stage; no frontend is
  implemented in Stage 1.
- **Orchestration:** LangGraph for future multi-step intake and evidence workflows.
- **Multimodal processing:** structured late fusion. Each modality produces typed
  evidence with source and confidence metadata; a later fusion step combines these
  records rather than merging raw modalities without structure.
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

## Approved model strategy

- Whisper Small for English speech recognition.
- African Voices Naija Small for Nigerian Pidgin speech recognition.
- Qwen3.5-2B for language understanding.
- MedGemma 1.5 4B for visual evidence extraction.
- Local-first inference with compatible quantization; optional cloud fallback.
- Hybrid keyword and vector retrieval.
- No paid API usage initially.

Model artifacts, inference runtimes, and adapters are not part of Stage 1. Model
availability, licensing, language performance, and clinical suitability must be
validated before integration. Model outputs are evidence for review, not diagnoses.

## Service boundaries

| Module | Responsibility |
| --- | --- |
| `services/intake` | Normalize patient-provided descriptions and maintain intake state. |
| `services/multimodal` | Define modality adapters and produce structured evidence with provenance. |
| `services/triage` | Later provide provisional urgency support with explicit human review. |
| `services/retrieval` | Retrieve approved guidance and facility information using keyword and vector methods. |
| `services/referral` | Later coordinate simulated referral records; no real dispatch. |
| `services/notifications` | Later emit simulated notifications; no external recipients. |
| `db` and `models` | SQLAlchemy engine/session and persisted domain records. |
| `api` and `schemas` | Versioned HTTP contracts and validation. |
| `core` | Runtime settings and cross-cutting application configuration. |

The API layer validates requests and invokes services. Services own domain behavior
and depend on provider adapters and persistence interfaces, not specific model
vendors. The database session is request-scoped and configured from environment
settings. The API status endpoint reports only whether a database URL is configured;
it does not expose credentials or require a live database to answer health checks.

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

## Planned data flow

1. A patient or authorized worker submits text, audio, or an image through the
   future mobile-responsive client.
2. Intake records the synthetic case and routes each available modality to its
   adapter.
3. Speech and language adapters produce transcript and language evidence; the
   vision adapter produces image observations. Evidence retains modality,
   provenance, and confidence fields.
4. Structured late fusion combines evidence into a reviewable case summary.
5. Retrieval combines keyword matching with vector search over approved content.
6. Triage support may suggest a provisional urgency category and rationale for
   professional review. It cannot autonomously dispatch or close a case.
7. A human-reviewed navigation workflow can use facility records and OSRM routes;
   referral and notification actions remain simulated in the prototype.
8. REST returns completed results, while SSE can later stream non-sensitive
   workflow progress.

## Data and privacy boundaries

Use synthetic patient data in this prototype. Keep secrets, local databases,
downloaded weights, temporary uploads, and sensitive files out of Git. Before any
real-world data use, define consent, retention, access control, audit, security,
and regulatory requirements. This repository does not yet implement those controls.

## Implementation stages

1. **Backend foundation (current):** project structure, dependency lock, settings,
   database session configuration, health/status APIs, documentation, tests, and
   lint checks.
2. **Domain and persistence:** synthetic case schemas/models, migrations, and
   PostgreSQL/PostGIS/pgvector development services.
3. **Intake and retrieval:** validated intake APIs, approved synthetic guidance,
   hybrid retrieval, and SSE progress events.
4. **Provider adapters and multimodal evidence:** interfaces and test doubles first;
   evaluate approved model artifacts and compatible local inference separately.
5. **Human-reviewed triage and navigation:** provisional support, facility matching,
   and OSRM routing with no autonomous dispatch.
6. **Simulated coordination and client:** referral/notification simulation, then a
   responsive React/TypeScript interface.
7. **Hardening:** privacy/security controls, evaluation, accessibility, observability,
   and CI/CD checks before any broader pilot.
