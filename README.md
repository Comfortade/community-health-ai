# Community Health AI

Community Health AI is a research prototype for multilingual, multimodal injury
intake and healthcare navigation in Nigeria. It explores how a person can explain
an injury in English or Nigerian Pidgin, add audio or an image, review what the
system extracted, and prepare information for a healthcare professional.

**This is not a medical device or a clinical service.** It does not diagnose,
autonomously triage, dispatch emergency services, or contact real hospitals. Use
synthetic information only. A healthcare professional must review every case.
If an injury may be an emergency, seek emergency care directly; do not wait for
this software or an online referral.

## What works

- Mobile-responsive patient and professional portals in English and Nigerian
  Pidgin, with a guest patient session and age-range choices.
- Text, WAV audio, and image intake; transcript correction; structured evidence
  with source and model provenance; follow-up questions and resumable cases.
- Explicit professional review, consent-based matching against local facility
  records, simulated referrals, and facility journey milestones.
- REST APIs and Server-Sent Events (SSE) for portal updates.
- A mock inference mode for deterministic testing and a local-first model mode
  for the approved checkpoints. The UI reports which mode is active.
- PostgreSQL/PostGIS/pgvector migrations and integration coverage. SQLite is
  available for a lightweight local demonstration.

The facility dataset and facility matching are informational. Imported records
do not verify whether a facility is open, capable, available, or appropriate for
a particular injury. The demo referral, acceptance, notification, and journey
states are stored locally and simulated.

## Architecture

```mermaid
flowchart LR
  P[Patient portal<br/>React + TypeScript] -->|REST / SSE| API[FastAPI modular monolith]
  C[Clinician and facility portals] -->|REST / SSE| API
  API --> IN[Intake and case services]
  IN --> WF[LangGraph workflow]
  WF --> FU[Structured late fusion<br/>source-linked observations]
  FU --> AD[Provider-independent adapters]
  AD --> ASR[Whisper Small<br/>English]
  AD --> PCM[African Voices<br/>Naija Small]
  AD --> LLM[Qwen3.5-2B]
  AD --> VIS[MedGemma 1.5 4B]
  API --> DB[(PostgreSQL<br/>PostGIS + pgvector)]
  API --> RET[Hybrid keyword/vector retrieval]
  RET --> E5[Multilingual E5 Small]
  API --> FAC[Facility matching and simulated referrals]
  FAC --> ROUTE[OSRM adapter<br/>synthetic coordinates only]
```

Models run locally on compatible Apple Silicon hardware when installed and
available. The repository contains adapters and instructions, not model weights.
Tests use explicit mock providers; mock results are identified as such.

## Technology

| Area | Stack |
|---|---|
| Backend | Python 3.11, FastAPI, Pydantic, SQLAlchemy, Alembic, Psycopg, HTTPX |
| Workflow and retrieval | LangGraph, structured multimodal fusion, keyword + vector retrieval |
| Data | PostgreSQL, PostGIS, pgvector; SQLite for lightweight demos and tests |
| Frontend | React, TypeScript, Vite, Leaflet |
| Interfaces | REST, Server-Sent Events |
| Local inference | MLX adapters on Apple Silicon; optional PyTorch/MPS or CPU E5 path |
| Quality and CI | Pytest, Ruff, Playwright, GitHub Actions, Docker Compose |
| Mapping and routing | OpenStreetMap tiles; OSRM only for explicitly synthetic locations |

## Models and measured inference

The following measurements were recorded on an Apple Silicon M5 Mac with 16 GB
unified memory, using short synthetic inputs and one model per process. Latency
includes lazy loading where it occurred. RSS is the operating-system process
high-water mark, not memory attributable only to model weights. These are smoke
measurements, not throughput or clinical-quality benchmarks.

| Purpose and model | Access / license | Smoke latency | Process peak RSS |
|---|---|---:|---:|
| English speech — [Whisper Small](https://huggingface.co/openai/whisper-small) | Apache-2.0, public | 2.21 s | 558,940,160 B |
| Nigerian Pidgin speech — [African Voices Naija Small](https://huggingface.co/Africanvoice/african_voices_naija_small) | Apache-2.0, public | 1.60 s | 717,438,976 B |
| Language understanding — [Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B) | Apache-2.0, public | 6.93 s | 846,528,512 B |
| Visual evidence — [MedGemma 1.5 4B](https://huggingface.co/google/medgemma-1.5-4b-it) | Gated; Health AI Developer Foundations terms apply; approved 4-bit MLX conversion used | 6.67 s | 1,944,813,568 B |
| Embeddings — [Multilingual E5 Small](https://huggingface.co/intfloat/multilingual-e5-small), query | MIT, public | 3.25 s | 949,796,864 B |
| Embeddings — Multilingual E5 Small, passage | MIT, public | 79 ms | 953,319,424 B |

A separate actual-model synthetic Pidgin workflow used African Voices, Qwen, and
MedGemma together. It completed in 46.6 seconds and produced seven structured
observations from six evidence records. This is distinct from the browser suite,
which uses mock AI to keep tests repeatable. See [the implementation report](docs/implementation_report.md)
and [model revisions, licenses, and provenance](docs/models.md) for context.

Model artifacts are not included in this repository. To run local inference,
obtain each model from its linked source, use its pinned revision in
`docs/models.md`, and follow its license and access conditions. MedGemma requires
the user to obtain access and accept the applicable terms. Do not commit model
weights or credentials. The default install and test suite do not download models
or require gated access.

## Patient and professional workflow

1. A patient selects a language, enters a preferred name and age range, and
   describes the concern in their own words.
2. The patient can attach audio and an image. Speech is transcribed for patient
   correction; visual and language outputs are kept as attributed evidence.
3. The patient answers follow-up questions and reviews the summary. Urgency stays
   **unassessed** unless a healthcare professional records a review.
4. With separate consent to share case details and location, the patient can
   search demonstration facilities. Matching can use the local GRID3 dataset;
   synthetic facilities are clearly marked.
5. A professional can review the case and record an urgency value. A referral
   and its notifications are simulated. The facility portal can accept the
   referral and record en-route, arrived, and admitted milestones.

All sample content and automated workflow inputs are synthetic. No real hospital
is contacted, no emergency response is initiated, and no paid API is used.

## Screenshots

These desktop and mobile captures show synthetic patient and clinician flows
with **Mock AI test mode** enabled. The map tiles are intentionally unavailable
in the automated environment.

| Patient summary — desktop | Clinician review — desktop |
|---|---|
| ![Synthetic patient summary in desktop Chrome](docs/assets/screenshots/desktop-patient-summary.png) | ![Synthetic clinician review in desktop Chrome](docs/assets/screenshots/desktop-clinician-review.png) |

| Patient summary — mobile | Clinician review — mobile |
|---|---|
| ![Synthetic patient summary in mobile Chrome](docs/assets/screenshots/mobile-patient-summary.png) | ![Synthetic clinician review in mobile Chrome](docs/assets/screenshots/mobile-clinician-review.png) |

## Installation and execution

Requirements: Python 3.11, uv, Node.js/npm, and Git. Docker is needed only for
PostgreSQL/PostGIS integration tests. No model weights are needed for the
mock-mode demonstration. Commands below run from the repository root.

```sh
uv sync --locked
mkdir -p .tools
```

Start a local mock-mode API and frontend in separate terminals:

```sh
INFERENCE_MODE=mock \
  .venv/bin/python -m uvicorn app.main:app --app-dir backend \
  --host 127.0.0.1 --port 8765
```

```sh
cd frontend
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173`. The API is at `http://127.0.0.1:8765`, with
interactive documentation at `/docs`. The patient flow uses a revocable guest
session. Professional login requires a credential supplied by the local
operator; there are no built-in credentials. Configure
`DEMO_PROFESSIONAL_ACCOUNTS` in an untracked `.env` using privately generated
values before using the professional portals. Never use the demonstration
authentication scheme for a public deployment.

To use PostgreSQL/PostGIS/pgvector, copy `.env.example` to the ignored `.env`,
set a private `POSTGRES_PASSWORD`, configure a PostgreSQL `DATABASE_URL`, then:

```sh
docker compose up -d db
.venv/bin/alembic upgrade head
```

Compose binds PostgreSQL to loopback. The default application database is local
SQLite under ignored `.tools/`; no password is embedded in source or configuration.

For local model inference, install the optional inference dependencies described
in `pyproject.toml`, acquire the exact approved model revisions listed in
`docs/models.md`, and set `INFERENCE_MODE=local`. The model cache and converted
artifacts belong under ignored `.tools/`. On Apple Silicon, the MLX adapters need
native Metal access. The server fails explicitly if a configured local model is
unavailable; it does not silently switch to mocks.

## Tests, lint, and CI

```sh
.venv/bin/pytest -q
.venv/bin/ruff check .
cd frontend
npm run build
npm run test:e2e
```

The portable backend tests use isolated synthetic data and mock inference.
PostgreSQL integration tests are optional and use the Compose service. Playwright
uses installed Google Chrome, with desktop and mobile viewports, generated WAV
and PNG inputs, and synthetic portal/referral workflows. It does not download a
browser. GitHub Actions runs locked backend tests and lint, frontend production
build, and browser tests against a temporary SQLite database and short-lived
synthetic credentials. CI does not download model weights.

For measured native smoke tests, see `scripts/native_model_smoke.py` and the
commands in [the implementation report](docs/implementation_report.md). Those
checks need the approved local artifacts and native inference runtime; they are
separate from ordinary tests and are not a clinical evaluation.

## Data attribution

- Facility matching can use [GRID3 Nigeria Health Facilities v4.0](https://data.grid3.org/datasets/GRID3::grid3-nga-health-facilities-v4-0),
  attributed to GRID3 and licensed CC BY 4.0. The source dataset is not committed;
  download and import instructions and provenance are in [docs/facility_data.md](docs/facility_data.md).
- Model names, source repositories, pinned revisions, licenses, and the
  African Voices model attribution (EqualyzAI and African Voices Team, 2025)
  are listed in [docs/models.md](docs/models.md).
  Follow each source's attribution and access terms when redistributing or
  deploying a model.
- Generated tests use synthetic audio, images, names, complaints, and locations.
  No private patient dataset is included.

## Clinical safety and known limits

- This prototype does not diagnose, recommend treatment, or autonomously assign
  clinical urgency. Its urgency state remains unassessed until a professional
  review is recorded; the workflow does not encode a validated triage protocol.
- AI output is evidence extraction for review, may be incorrect or incomplete,
  and must not be treated as clinical truth. A user correction is preserved as
  distinct evidence.
- Referral notifications and facility milestones are simulated. No actual
  hospital, emergency service, clinician, or patient is contacted.
- The application is a local research prototype, not production-ready for
  personal health information. Its demonstration authentication, storage,
  retention, monitoring, availability, and governance controls are not suitable
  for real care.
- Nigerian Pidgin terminology needs review by a native speaker. Safari/iOS media
  permissions and codecs need device testing. GRID3 records are not proof of
  current operations or service availability.

## Project license

There is no repository-wide `LICENSE` file yet. The model and dataset licenses
listed above apply to those separate materials; they do not set a license for
this project's source code. Confirm the project's source license before inviting
reuse or contributions.

See [architecture](docs/architecture.md), [implementation stages](docs/implementation_plan.md),
[verified implementation report](docs/implementation_report.md), and the
resumable checkpoint in [docs/progress.md](docs/progress.md).
