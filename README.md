# Community Health AI

A local-first research prototype for multilingual injury intake, evidence review,
and healthcare navigation in Nigeria.

## Problem

People in resource-constrained settings may face barriers describing an injury,
communicating across languages and formats, and finding a suitable place to seek
care. This prototype explores ways to improve communication, support structured
injury assessment by professionals, and navigate local facility information.

It is **not a medical device or clinical service**. It does not diagnose,
autonomously triage, dispatch emergency services, or contact real hospitals. Use
synthetic information only. If an injury may be an emergency, seek emergency care
directly; do not wait for this software or a digital referral.

## Implemented features

- Patient access without registration, using a revocable guest session.
- English and Nigerian Pidgin patient flows.
- Natural-language, audio, image, and structured body-location intake.
- Local-first speech, language, vision, and embedding model adapters; explicit
  mock mode for repeatable testing.
- Structured late multimodal fusion that keeps source and model provenance.
- Adaptive follow-up questions, transcript correction, and resumable cases.
- Healthcare professional review; clinical urgency remains unassessed until a
  professional records a review.
- Consent-based geospatial facility matching using PostGIS and local facility
  records.
- Simulated referral notifications and real-time portal updates over SSE.
- Patient journey tracking for en-route, arrived, and admitted states.

Facility matching and all referral, notification, acceptance, and journey events
are demonstration workflows. No real provider is notified or contacted, and a
facility record does not establish that it is open, suitable, or available.

## Application screenshots

These captures use synthetic patient details and mock AI. Automated map tiles
are blocked; the facility screenshot shows the local demonstration map and
fictional facilities.

| View | Screenshot |
|---|---|
| Patient welcome | ![Patient welcome screen](docs/images/patient-welcome.png) |
| Multimodal intake | ![Synthetic text, audio, and image intake](docs/images/multimodal-intake.png) |
| Assessment summary | ![Synthetic assessment summary with urgency unassessed](docs/images/assessment-summary.png) |
| Facility map | ![Fictional facility results and map](docs/images/facility-map.png) |
| Healthcare professional dashboard | ![Synthetic professional case dashboard](docs/images/professional-dashboard.png) |

## Architecture

```mermaid
flowchart LR
  Patient[Patient portal<br/>React + TypeScript] -->|REST / SSE| API[FastAPI modular monolith]
  Pro[Clinician and facility portals] -->|REST / SSE| API
  API --> Intake[Intake and case services]
  Intake --> Graph[LangGraph orchestration]
  Graph --> Fusion[Structured late multimodal fusion<br/>source-linked observations]
  Fusion --> Adapters[Provider-independent model adapters]
  Adapters --> Whisper[Whisper Small<br/>English ASR]
  Adapters --> Naija[African Voices Naija Small<br/>Pidgin ASR]
  Adapters --> Qwen[Qwen3.5-2B<br/>language understanding]
  Adapters --> MedGemma[MedGemma 1.5 4B<br/>visual evidence]
  API --> Retrieval[Hybrid keyword + vector retrieval]
  Retrieval --> E5[Multilingual E5 Small]
  API --> DB[(PostgreSQL<br/>PostGIS + pgvector)]
  API --> Referral[Facility matching and<br/>simulated referral services]
  Referral --> OSRM[OSRM adapter<br/>synthetic coordinates only]
```

## Technology stack

| Area | Used technology |
|---|---|
| Backend and API | Python 3.11, FastAPI, Pydantic Settings, SQLAlchemy, Alembic, Psycopg, HTTPX, Uvicorn |
| Workflow and evidence | LangGraph, Pydantic evidence contracts, structured late fusion, adaptive clarification |
| Database | PostgreSQL 17, PostGIS, pgvector; SQLite for a lightweight local demo and portable tests |
| Frontend | React, TypeScript, Vite, Leaflet |
| Interfaces | REST and Server-Sent Events |
| Model runtime | PyTorch/Transformers on CPU, compatible NVIDIA CUDA, and Apple MPS; optional MLX on Apple Silicon |
| Infrastructure and checks | Docker Compose, GitHub Actions, uv, Pytest, Ruff, Playwright |
| Maps and routing | OpenStreetMap tiles; OSRM is restricted to explicitly synthetic coordinates |

### Models and inference performance

The measurements below are actual native smoke-test results from an Apple
Silicon M5 Mac with 16 GB unified memory. Inputs were synthetic; each model ran
in a fresh process and passed its output-contract and unload checks. Latency
includes lazy load when it occurred. Peak RSS is the process high-water mark,
not model-only memory. These are engineering smoke measurements, not throughput
or clinical-quality benchmarks.

| Model and purpose | Access / license | Latency | Process peak RSS |
|---|---|---:|---:|
| [Whisper Small](https://huggingface.co/openai/whisper-small), English speech | Apache-2.0, public | 2,212 ms | 558,940,160 B |
| [African Voices Naija Small](https://huggingface.co/Africanvoice/african_voices_naija_small), Pidgin speech | Apache-2.0, public | 1,603 ms | 717,438,976 B |
| [Qwen3.5-2B](https://huggingface.co/Qwen/Qwen3.5-2B), language understanding | Apache-2.0, public | 6,934 ms | 846,528,512 B |
| [MedGemma 1.5 4B](https://huggingface.co/google/medgemma-1.5-4b-it), visual evidence | Gated; Health AI Developer Foundations terms; approved 4-bit MLX conversion used | 6,666 ms | 1,944,813,568 B |
| [Multilingual E5 Small](https://huggingface.co/intfloat/multilingual-e5-small), query embedding | MIT, public | 3,250 ms | 949,796,864 B |
| Multilingual E5 Small, passage embedding | MIT, public | 79 ms | 953,319,424 B |

The browser suite uses explicitly labeled mock inference. A separate actual-model
synthetic multimodal workflow was previously verified and is documented with
the model revisions and detailed results in [`docs/models.md`](docs/models.md)
and [`docs/implementation_report.md`](docs/implementation_report.md).
The table above contains the previously measured native MLX run. A separate
Transformers CPU run on the cached Whisper Small snapshot transcribed synthetic
speech in **3,766 ms** with **1,568,300,597 bytes** peak process RSS. No actual
Transformers CUDA or non-Apple host inference has been verified.

### Attribution and third-party restrictions

- The African Voices model card requests citation of EqualyzAI and the African
  Voices Team (2025), and identifies Whisper Small as its base model. See the
  [model card](https://huggingface.co/Africanvoice/african_voices_naija_small#citation).
- MedGemma is governed by the Health AI Developer Foundations terms. Users must
  review and accept the terms on Hugging Face before downloading gated source
  files. The 4-bit conversion does not remove the source model's restrictions.
  See the [MedGemma model page](https://huggingface.co/google/medgemma-1.5-4b-it).
- Model names, pinned revisions, model-card links, runtime choices, and the
  remaining attributions are listed in [`docs/models.md`](docs/models.md).
- Core Python and frontend dependencies retain their own licenses in package
  metadata and lockfiles. A project license does not relicense those packages,
  model weights, or external data.

## Repository structure

```text
backend/app/          API routes, settings, database, ORM, schemas, services
alembic/              database migrations
frontend/src/         patient and professional portals
frontend/e2e/         desktop/mobile browser workflows
scripts/              facility import, demo setup, and native model checks
tests/                unit, API, PostgreSQL, and opt-in model tests
docs/                 architecture, plans, provenance, reports, and images
data/                 runtime upload location (ignored; not source data)
```

Local environments, Hugging Face caches, converted checkpoints, uploads,
temporary browser output, and downloaded datasets belong in ignored local paths;
they are not part of the repository structure or publication.

## Prerequisites and supported configurations

- **Shared:** Docker Engine/Desktop with Docker Compose v2.30+ for the
  containerized local stack; Git and several GB for container images and caches.
- **Host development:** Python **3.11** and uv **0.14+** for the API; Node.js
  **22+** and npm for the frontend. Node and Python are not needed on the host
  when using the full Compose stack.
- **Apple Silicon macOS:** MLX is an optional optimized runtime and must run in a
  native ARM64 host process with Metal access. This path was verified on an M5
  with 16 GB unified memory. MLX does not run inside the Linux Compose API.
- **CPU:** PyTorch/Transformers runs on CPU on supported Python 3.11 systems.
  CPU inference can be slow. Plan for at least 8 GB RAM for Whisper/E5, 16 GB
  for Qwen, and **32 GB or more** for full precision MedGemma; these are planning
  estimates, not measured minimums.
- **NVIDIA CUDA:** Requires a CUDA-capable NVIDIA GPU, compatible host driver,
  Docker GPU support for container use, and a PyTorch build with CUDA enabled.
  About 16 GB VRAM is a practical starting point for the approved set, especially
  unquantized MedGemma; no CUDA inference has been verified for this project.
- **Storage:** The mock demo needs a few GB. The existing MLX checkpoints total
  about 10.4 GB. Full Transformers-format model snapshots, including the original
  gated MedGemma source, total about 15.6 GB; reserve **30 GB or more** for
  caches and temporary files. Weights are never included in Git or Docker images.
- **Browser checks:** Google Chrome is installed and verified. Firefox and
  Playwright WebKit browsers are not installed in this environment; no browser
  binaries were downloaded. The React frontend itself is OS-independent and
  communicates with FastAPI using HTTP/SSE.

The Compose PostgreSQL image is published for both `linux/amd64` and
`linux/arm64`; Docker selects the host architecture. See the
[Wodby PostgreSQL image documentation](https://github.com/wodby/postgres#readme).

## Quick start: PostgreSQL and mock AI

The repository has no published Git remote yet. After the owner creates and
approves a GitHub repository, clone its actual URL, then run these commands from
the project root. The clone command intentionally uses a placeholder because no
remote URL is configured here.

```sh
git clone <approved-repository-url> community-health-ai
cd community-health-ai
uv sync --locked
cd frontend && npm ci && cd ..
mkdir -p .tools
cp .env.example .env
python3 scripts/configure_compose_env.py
```

Start PostgreSQL, apply migrations, load the two fictional demonstration
facilities, and create private professional portal credentials if desired:

```sh
docker compose up -d --wait db
uv run alembic upgrade head
PYTHONPATH=backend uv run python scripts/seed_demo_facilities.py
python3 scripts/configure_demo_credentials.py
```

Start the API in one terminal:

```sh
INFERENCE_MODE=mock .venv/bin/python -m uvicorn app.main:app --app-dir backend \
  --host 127.0.0.1 --port 8765
```

Start the frontend in a second terminal:

```sh
cd community-health-ai/frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173`. API health is at `/health`, status is at
`/api/v1/status`, and Swagger is at `http://127.0.0.1:8765/docs`.

### Patient and professional demonstration access

Patients start at the welcome screen and create a revocable guest session; no
account or bearer token is needed. For professional portal access, run
`scripts/configure_demo_credentials.py` before starting the API. It generates
random clinician and facility credentials in the ignored `.env` without printing
them. Read the appropriate value locally from `.env` and enter it into the
password field. Never paste it into source code, a screenshot, an issue, or a
public message. These credentials are for a private local demonstration only.

### Stop and restart

Press `Ctrl+C` in the API and frontend terminals. Stop the database with
`docker compose stop db`; its volume remains for the next run. Restart with
`docker compose start db`, then run the API and frontend commands again. Avoid
`docker compose down -v` unless you intend to delete the local database volume.

## Full local Docker Compose stack

The same loopback-only Compose stack runs on Docker Desktop for macOS/Windows
and Docker Engine on Linux. It builds the FastAPI image and static React frontend
for the host architecture, starts PostgreSQL/PostGIS/pgvector, and defaults to
explicit mock inference. On Windows PowerShell, use `Copy-Item` for the template;
the commands below work in PowerShell, macOS shells, and Linux shells:

```powershell
Copy-Item .env.example .env
python scripts/configure_compose_env.py
python scripts/configure_demo_credentials.py
docker compose up -d --build --wait
docker compose exec api /app/.venv/bin/alembic upgrade head
docker compose exec api /app/.venv/bin/python /app/scripts/seed_demo_facilities.py
```

Open `http://127.0.0.1:5173`; the API stays on `http://127.0.0.1:8765`.
The optional clinician and facility tokens are written only to the ignored `.env`.
To watch logs, use `docker compose logs -f api frontend db`. Stop with
`docker compose stop`; restart with `docker compose up -d`. `docker compose down`
removes containers but preserves the database volume. Do not use `down -v` unless
you intend to delete it.

This Compose application is for local development/demonstration and is not a
public deployment recipe. Ports bind to loopback. A public service needs separate
TLS, authentication, data handling, security, and operational review.

## Execution modes

### A. Lightweight demonstration (no large model downloads)

Use the Quick Start above. It explicitly sets `INFERENCE_MODE=mock`, so synthetic
transcripts and deterministic test outputs are labeled as mock. It uses the
local PostgreSQL service and fictional facility seeds. To skip Docker entirely,
copy `.env.example` to `.env`, create `.tools`, and run
`PYTHONPATH=backend .venv/bin/python scripts/init_browser_test_db.py` followed by
`PYTHONPATH=backend .venv/bin/python scripts/seed_demo_facilities.py`; then start
the API with `INFERENCE_MODE=mock`. This SQLite path is for a local demonstration,
not deployment.

### B. Actual local AI inference

Runtime selection is explicit and provider-independent. `INFERENCE_RUNTIME=auto`
prefers MLX on native Apple Silicon when its optional packages are installed;
otherwise it selects Transformers when available. Transformers supports PyTorch
CPU, compatible NVIDIA CUDA, and Apple MPS. `INFERENCE_DEVICE=auto` selects an
available accelerator before CPU. An explicit unsupported device is reported in
`/api/v1/status` and inference returns an error. The service never changes to
mock inference unless `INFERENCE_MODE=mock` is explicitly selected.

For native CPU/CUDA/MPS Transformers inference, install the optional extra:

```sh
uv sync --locked --extra inference-transformers
INFERENCE_MODE=local INFERENCE_RUNTIME=transformers INFERENCE_DEVICE=cpu \
  .venv/bin/python -m uvicorn app.main:app --app-dir backend \
  --host 127.0.0.1 --port 8765
```

For NVIDIA CUDA, use a PyTorch CUDA build compatible with the installed NVIDIA
driver and selected GPU. PyTorch packaging changes over time; use the official
[PyTorch install selector](https://pytorch.org/get-started/locally/) for the
host platform and CUDA version, then verify `torch.cuda.is_available()` before
setting `INFERENCE_DEVICE=cuda`. The project has no CUDA hardware test results.

For Apple Silicon optimized inference, install the optional MLX extra and run
the API in native macOS Python:

```sh
uv sync --locked --extra inference-mlx --extra embedding-local
INFERENCE_MODE=local INFERENCE_RUNTIME=mlx INFERENCE_DEVICE=auto \
  .venv/bin/python -m uvicorn app.main:app --app-dir backend \
  --host 127.0.0.1 --port 8765
```

Authenticate with the official Hugging Face CLI device flow. The token is stored
outside Git under ignored `.tools/` storage; do not put it in shell history or
source code:

```sh
HF_HOME=.tools/huggingface uv run hf auth login
HF_HOME=.tools/huggingface uv run hf auth whoami
```

Before downloading MedGemma, sign in to Hugging Face in a browser and accept the
Health AI Developer Foundations terms on the [official model page](https://huggingface.co/google/medgemma-1.5-4b-it).
Only then download the approved, pinned revisions below. The portable Transformers
runtime needs the original gated Transformers-format snapshot; the MLX path uses
the separately pinned 4-bit conversion. Model weights remain in ignored
`.tools/hf-cache/`; do not commit or redistribute restricted files.

```sh
HF_HOME=.tools/huggingface uv run hf download openai/whisper-small \
  --revision 973afd24965f72e36ca33b3055d56a652f456b4d --cache-dir .tools/hf-cache
HF_HOME=.tools/huggingface uv run hf download Africanvoice/african_voices_naija_small \
  --revision 8d67396f7e2ab94181eb8c63b62115b2246b8299 --cache-dir .tools/hf-cache
HF_HOME=.tools/huggingface uv run hf download Qwen/Qwen3.5-2B \
  --revision 15852e8c16360a2fea060d615a32b45270f8a8fc --cache-dir .tools/hf-cache
HF_HOME=.tools/huggingface uv run hf download mlx-community/medgemma-1.5-4b-it-4bit \
  --revision 762746b7a72b0b68dd8fa3f9aea5dc3980674d23 --cache-dir .tools/hf-cache
HF_HOME=.tools/huggingface uv run hf download google/medgemma-1.5-4b-it \
  --revision 91850547d9f0b2fdd21aa7c5f4f3d1a8a52c243b --cache-dir .tools/hf-cache
HF_HOME=.tools/huggingface uv run hf download intfloat/multilingual-e5-small \
  --revision 614241f622f53c4eeff9890bdc4f31cfecc418b3 --cache-dir .tools/hf-cache
```

The approved MedGemma MLX conversion is a quantized format of the selected model,
not a replacement model. The project does not bundle either the original gated
weights or the conversion. Run native synthetic model checks (the script uses
one fresh process per model and may fetch only its pinned Whisper converter if
that converter is not already cached):

```sh
.venv/bin/python scripts/native_model_smoke.py
```

To run the synthetic speech-plus-image LangGraph workflow on macOS, which uses
the system `say` and `afconvert` utilities:

```sh
PYTHONPATH=backend INFERENCE_MODE=local \
  .venv/bin/python scripts/native_multimodal_workflow.py
```

For the containerized CPU Transformers path, set these values in the ignored
`.env`, then rebuild the API image:

```text
API_BUILD_TARGET=transformers
COMPOSE_INFERENCE_MODE=local
INFERENCE_RUNTIME=transformers
INFERENCE_DEVICE=cpu
```

Run `docker compose up -d --build`. For NVIDIA CUDA, install Docker's NVIDIA GPU
support, set `INFERENCE_DEVICE=cuda`, and run
`docker compose -f docker-compose.yml -f docker-compose.cuda.yml up -d --build`.
The model cache must already contain the exact approved local snapshots. The
container has no network model fallback. On Apple Silicon, use the native host
MLX command above for Metal acceleration; Linux containers use CPU or an exposed
CUDA device, not Metal.

Check `/api/v1/status` for selected runtime/device and runtime availability.
Actual inference tests and mocked application tests are reported separately.

## GRID3 facility data

The project can use **GRID3 NGA Health Facilities v4.0**, a static source layer
covering all 36 Nigerian states and the FCT. The published layer reports 70,235
source features. The local import accepted 58,529 records with usable location
and source identifiers and skipped 11,706 that could not be spatially indexed.
Attribution is **GRID3 NGA Health Facilities v4.0, GRID3/CIESIN, CC BY 4.0**.
The source is not bundled with this repository. See the [GRID3 Nigeria data page](https://grid3.org/geospatial-data-nigeria),
[official dataset record](https://data.grid3.org/datasets/GRID3::grid3-nga-health-facilities-v4-0),
and [`docs/facility_data.md`](docs/facility_data.md) for provenance.

After configuring the local database, acquire and import the public dataset:

```sh
.venv/bin/python scripts/download_grid3_v4.py
PYTHONPATH=backend .venv/bin/python scripts/import_grid3_v4.py
```

The downloader validates item ID, expected count, coverage, required fields,
resumable pages, and the final checksum. Source data remains under ignored
`.tools/datasets/`. The older v3.0 layer is preserved as a fallback. Facility
capabilities and live availability remain unknown unless independently verified.

## Tests and CI

Run portable backend tests and lint:

```sh
.venv/bin/pytest -q
.venv/bin/ruff check .
```

With the Compose database running, PostgreSQL integration checks and schema
drift check are:

```sh
TEST_DATABASE_URL="$(PYTHONPATH=backend .venv/bin/python -c 'from app.core.config import Settings; print(Settings().database_url)')" \
  .venv/bin/pytest -q -m postgresql tests/integration
.venv/bin/alembic check
```

Build and exercise the frontend with installed Chrome:

```sh
cd frontend
npm run build
npm run test:e2e
```

The browser suite needs a local API and frontend, a SQLite test database, and
generated process-local clinician/facility tokens. It runs mocked AI workflows;
it does not download models or a browser. GitHub Actions configures locked Python
dependencies, backend tests and Ruff, the frontend production build, and desktop/
mobile Playwright tests with a temporary SQLite database. The workflow currently
installs the CPU-only PyTorch wheel for its portable runtime/adapter contract job
to avoid pulling Linux CUDA libraries onto a CPU runner. It does not run
PostgreSQL integration or actual model inference. It has not been run on GitHub
successfully yet: its first run failed before job creation due a YAML quoting
error. The error is fixed and actionlint passes; the next push triggers a clean
hosted run.

Verified local results: **100 backend tests passed** in the portable suite;
**8 PostgreSQL integration tests passed** separately; **8/8 Playwright cases
passed** in desktop/mobile Chrome using mock inference; all **5 native model
smoke checks passed** separately using actual local models and synthetic inputs.
The portable runtime/adapter tests also passed **8/8** in an emulated Linux
amd64 container with CPU-only PyTorch; they validate contracts, not actual model
inference on Linux.
Ruff, locked uv resolution, frontend production build, and PostgreSQL Alembic
drift check passed. A clean temporary copy also passed `uv sync --locked`,
`npm ci`, and `npm run build` with the existing Python 3.11 interpreter. Details
and measurements are in
[`docs/implementation_report.md`](docs/implementation_report.md). The 11
optional PostgreSQL/model tests are skipped by the default portable Pytest run.

## Troubleshooting

- **Database connection fails:** check `docker compose ps` and
  `docker compose logs db`; ensure `.env` has the same generated password in
  `POSTGRES_PASSWORD` and the encoded `DATABASE_URL`. The service binds to
  loopback port 5432. Run migrations after the database is healthy.
- **Model unavailable:** confirm `INFERENCE_MODE=local`, that the requested
  revision is downloaded in `.tools/hf-cache`, and that the paths in `.env`
  match `docs/models.md`. Run `scripts/native_model_smoke.py` for isolated
  diagnostics. The API does not fallback to mock inference.
- **MedGemma download denied:** authenticate with `HF_HOME=.tools/huggingface
  uv run hf auth login`, then accept the Health AI Developer Foundations terms
  in the browser on the original model page. Follow any separate terms presented
  for the quantized repository.
- **Recording or upload does not work:** open the app through `localhost` or
  `127.0.0.1` so the browser treats it as a secure local context. Confirm the
  browser microphone permission and try WAV or a supported image. MP3, FLAC, and
  Ogg ASR may need an approved decoder; no system-wide FFmpeg install is included.
- **Apple Silicon inference fails:** run the API directly in native macOS Python,
  not inside Docker, Rosetta, or a sandbox without Metal access. Verify the Python
  process is ARM64 and that the optional MLX dependencies are installed in `.venv`.
- **CUDA is not selected:** check `nvidia-smi`, host driver compatibility,
  `torch.cuda.is_available()`, `INFERENCE_RUNTIME=transformers`, and
  `INFERENCE_DEVICE=cuda`. Docker additionally needs its NVIDIA GPU runtime and
  the `docker-compose.cuda.yml` override. Unsupported CUDA reports an error; it
  does not substitute CPU unless `INFERENCE_DEVICE=auto` is selected.
- **Transformers model is unavailable:** install
  `uv sync --locked --extra inference-transformers`, download the exact pinned
  source snapshot to `.tools/hf-cache`, and verify its configured path. MedGemma
  requires accepted gated terms and the full source snapshot for Transformers.
- **Firefox or Safari/WebKit browser test is unavailable:** this checkout has
  only verified Chrome. Install the desired Playwright browser with its official
  Playwright command only after reviewing the binary download; no browser binary
  is downloaded by the normal test or CI commands.

## Safety, limitations, and license

- No autonomous clinical triage, diagnosis, treatment recommendation, emergency
  dispatch, or real-hospital notification is implemented. Urgency starts
  unassessed and requires a professional review; no validated triage protocol is
  configured.
- Model outputs may be wrong or incomplete. Audio transcripts need patient
  correction; image observations are preliminary evidence only. A healthcare
  professional must review every case.
- Referral notifications and facility journey milestones are simulated. GRID3 is
  static, non-exhaustive, and not proof that a listed site is operating or able
  to provide a service. OSRM never receives non-synthetic patient coordinates.
- This local research prototype is not suitable for identifiable health
  information or real care. Authentication, retention, operations, security,
  governance, and availability controls need substantial work. Nigerian Pidgin
  text needs native-speaker review; Safari/iOS media behavior needs device tests.
- There is no repository-wide source `LICENSE` yet. **Recommendation:** Apache
  License 2.0 for original project code, subject to owner approval. It is a
  widely used permissive license with express patent provisions; it would not
  grant rights to third-party model weights, dataset contents, trademarks, or
  other separately licensed material. See the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0.html).
