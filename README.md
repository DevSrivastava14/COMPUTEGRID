<div align="center">

# ⬡ ComputeGrid

### A distributed scientific computing platform

Submit computational jobs through a REST API or a web UI. Jobs are queued in **Redis**, claimed atomically by independent **worker** processes, executed with **NumPy**, and persisted in **PostgreSQL**.

![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.141-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/tests-214%20passing-brightgreen)

<br>

<img src="docs/screenshots/ui-home.jpg" alt="ComputeGrid web UI" width="900">

</div>

---

## 📑 Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Web UI](#-web-ui)
- [Architecture](#-architecture)
- [Quick Start](#-quick-start)
- [Scientific Workloads](#-scientific-workloads)
- [Validation](#-validation)
- [Benchmarks](#-benchmarks)
- [API Reference](#-api-reference)
- [Job Lifecycle](#-job-lifecycle)
- [Reliability](#-reliability)
- [Testing & CI](#-testing--ci)
- [Project Structure](#-project-structure)
- [Roadmap](#-roadmap)

---

## 🔭 Overview

ComputeGrid is a small but production-minded distributed job system. A client submits a workload (for example, "multiply two 500×500 matrices"); the API stores the job, pushes its ID onto a queue, and returns immediately. Any number of worker processes pull jobs from the queue, run the computation, and write results back to the database, where they can be polled by job ID.

It demonstrates the building blocks of real distributed systems: **durable state, queue-based dispatch, atomic claiming, bounded retries, and crash recovery**.

## ✨ Features

| | Feature | Description |
|---|---|---|
| 🌐 | **REST API** | Submit and query jobs over HTTP, with interactive OpenAPI docs |
| 🖥️ | **Web UI** | Pick a workload, tune parameters, dispatch, and watch results live |
| 🗄️ | **Persistent storage** | PostgreSQL is the single source of truth for all job state |
| 📬 | **Redis queue** | Fast FIFO dispatch of pending job IDs |
| ⚙️ | **Independent workers** | Run as many worker processes as you like, in parallel |
| 🔒 | **Atomic claiming** | Conditional `UPDATE … WHERE status = 'queued'` guarantees no duplicate execution |
| 🔁 | **Automatic retries** | Failed jobs are re-queued up to `MAX_RETRIES = 3` before becoming `failed` |
| 🩹 | **Stale-job recovery** | Jobs stuck in `running` for over 10 minutes can be detected and re-queued |
| 🐳 | **One-command stack** | Docker Compose brings up PostgreSQL, Redis, API, and worker together |
| ✅ | **CI** | GitHub Actions runs all 214 tests on every push and pull request to `main` |

## 🖥️ Web UI

ComputeGrid ships with a web interface for submitting jobs and inspecting results without touching `curl`.

### 1 · Choose a workload
Pick Matrix Statistics, Matrix Multiplication, Data Statistics, or Monte Carlo Attenuation.

![Select a workload](docs/screenshots/ui-home.jpg)

### 2 · Configure and dispatch
Tune workload parameters (such as photon count `N`, slab thickness `x`, attenuation coefficient `μ`, and optional reproducible seed) and submit the job.

![Configure parameters and dispatch](docs/screenshots/ui-configure.jpg)

### 3 · Watch it complete
Live job status, Beer–Lambert agreement bar with color-coded `z`-score pill, counts, generated seed, and execution time.

![Completed job result](docs/screenshots/ui-result.jpg)

### 4 · Run an interactive Beer–Lambert thickness scan
Dispatch one `POST /campaigns` per slab thickness, poll `GET /campaigns/{id}` live, and overlay simulated transmission (`±1σ` error bars) on the analytic `exp(-μx)` curve alongside `±1σ` coverage KPIs and a [per-campaign results table](docs/screenshots/ui-thickness-table.jpg).

![Interactive Beer-Lambert thickness scan SVG plot](docs/screenshots/ui-thickness-scan.jpg)

**What the UI gives you**

- **4 scientific workloads** with descriptions, parameter sliders/inputs, and optional PRNG seed support
- **Live results panel** showing job status (`queued` → `running` → `completed`), Beer–Lambert agreement bar, `z`-score badge, and computed metrics
- **Interactive thickness-scan SVG chart** backed by `/campaigns` with zero external JS libraries or build steps
- **Expected result fields**, **pipeline view**, and live **API status indicator** in the header

## 🏗️ Architecture

```mermaid
flowchart LR
    C([Client / Web UI]) -->|POST /jobs or /campaigns| API[FastAPI :8000]
    C -->|GET /jobs/id or /campaigns/id| API
    API -->|1. insert job: queued| PG[(PostgreSQL)]
    API -->|2. RPUSH job ID| R[(Redis queue)]
    R -->|BLPOP job ID| W1[Worker 1]
    R -->|BLPOP job ID| W2[Worker N]
    W1 -->|atomic claim + write result| PG
    W2 -->|atomic claim + write result| PG
    API -->|read status / result| PG
```

**Design principles**

- **PostgreSQL is the source of truth.** Redis only holds job IDs; losing the queue never loses a job.
- **Workers are stateless and interchangeable.** Scale out by starting more of them.
- **Claiming is a database operation**, not a queue operation, so correctness does not depend on Redis semantics.

## 🚀 Quick Start

### Option A: Docker Compose (recommended)

**Prerequisites:** Docker and Docker Compose.

For a volume created before Alembic, follow the existing-database instructions below before the first startup.

```bash
# Start PostgreSQL + Redis + API + Worker
docker compose up --build
```

| Service | URL |
|---|---|
| Web UI / API | http://localhost:8000 |
| Interactive API docs | http://localhost:8000/docs |

```bash
# Stop and remove containers
docker compose down

# Also remove the persistent PostgreSQL volume
docker compose down -v
```

> Compose runs the one-shot `migrate` service after PostgreSQL becomes healthy. Both the API and worker wait for its successful exit. Set `COMPUTEGRID_API_PORT` to change the host port (default 8000).

### Option B: Local development

**Prerequisites:** Python 3.13, PostgreSQL and Redis running locally.

```bash
# 1. Clone and enter the repository
git clone <repo-url>
cd COMPUTEGRID

# 2. Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate         # Windows
# source .venv/bin/activate    # macOS / Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
copy .env.example .env         # Windows  (use `cp` on macOS / Linux)
# Edit .env and set DB_PASSWORD to your local PostgreSQL password

# 5. Apply migrations (for a pre-Alembic database, see below first)
python -m alembic upgrade head
python -m alembic check

# 6. Start the API server
uvicorn app.main:app --reload

# 7. Start a worker (separate terminal, venv activated)
python -m app.worker
```

Start additional workers in more terminals to process jobs in parallel.

### Adopt an existing jobs database

Alembic records the installed revision in `alembic_version`. A pre-Alembic database already has a `jobs` table. Follow these steps once for each such database or Compose volume.

1. Stop its API and workers and take a PostgreSQL backup. Restore the backup to a disposable database for the first rehearsal.
2. Inspect the existing schema with `psql` using `\d+ public.jobs`. Compare it with the SQL from `python -m alembic upgrade 0001_jobs_baseline --sql`. Check column names and types, nullability, defaults, the identity generator and primary key. Column order may differ. Resolve any other schema differences before stamping.
3. Point the application settings at the verified database. Run `python -m alembic stamp 0001_jobs_baseline`, then `python -m alembic upgrade head` and `python -m alembic check`. Confirm `python -m alembic current` reports `0002_campaigns (head)` and existing jobs still have their results and a null campaign ID.
4. For an existing **Compose volume**, use the same verification and backup procedure. Build the new migration image with `docker compose build migrate`, then run `docker compose run --rm migrate python -m alembic stamp 0001_jobs_baseline` against the verified volume. Start normally with `docker compose up --build -d`.

On a disposable database, `python -m alembic downgrade 0001_jobs_baseline` removes campaign records and job associations while retaining the jobs table. Re-upgrade with `python -m alembic upgrade head`. Downgrading the baseline itself drops the jobs table.

## 🧪 Scientific Workloads

Jobs are dispatched by `job_type`. Four workloads are implemented in `app/compute.py`.

| `job_type` | What it does | Input | Default | Result fields |
|---|---|---|---|---|
| `matrix_stats` | Generates a random N×N matrix and computes summary statistics | `size` | `100` | `shape`, `mean`, `std`, `min`, `max`, `sum` |
| `matrix_multiply` | Multiplies two random N×N matrices with `numpy.matmul` | `size` | `100` | `shape`, `mean`, `std`, `min`, `max` |
| `data_stats` | Generates a random 1D dataset and computes descriptive statistics | `size` | `1000` | `size`, `mean`, `std`, `min`, `max`, `sum`, `median` |
| `monte_carlo_attenuation` | Samples transmission through a uniform, purely absorbing slab and compares it with the Beer-Lambert prediction | `n_photons` (1–50,000,000), `thickness` (>0 cm), `mu` (≥0 per cm), optional nonnegative integer `seed` | 1,000,000 photons, 1 cm, 1 per cm, generated seed | Inputs and seed, `transmitted`, `absorbed`, `transmission_fraction`, `std_error`, `analytic_transmission`, `z_score`, `mean_free_path`, `runtime_seconds` |

New workloads are added by writing a function and registering it in the dispatch table in `app/compute.py`.

## 📊 Validation

`monte_carlo_attenuation` is a toy pure-absorption slab model inspired by particle-detector simulation (not a full transport code such as Geant4). Its statistical accuracy is validated directly against the analytic Beer–Lambert law $p = e^{-\mu x}$ using deterministic `SeedSequence` streams:

- **1/√N error convergence** (`validation/error_scaling.py`, `N = 10^3` to `10^6`, `R = 200` seeds per `N`, `μ = 0.5 cm⁻¹`, `x = 2.0 cm`): OLS log-log slope = **`-0.5024`** (theoretical `-0.5000`). [Raw JSON](validation/results/error-scaling.json)
- **Standard normal z-score distribution** (`validation/zscore_distribution.py`, `N = 10^5`, `R = 1,000` independent seeds): `mean = +0.0031`, `std = 1.0083`, `68.3%` within `±1σ` (theoretical `68.3%`), `95.0%` within `±2σ` (theoretical `95.4%`), `max |z| = 3.28` (`0` beyond `4σ`). [Raw JSON](validation/results/zscore-distribution.json)

![Monte Carlo 1/sqrt(N) error scaling](docs/validation/error-scaling.png)

![Monte Carlo z-score distribution vs N(0, 1)](docs/validation/zscore-distribution.png)

Regenerate both figures from committed data (requires `pip install -r requirements-dev.txt`):

```bash
python -m validation.error_scaling --from-json validation/results/error-scaling.json
python -m validation.zscore_distribution --from-json validation/results/zscore-distribution.json
```

## ⚡ Benchmarks

Full methodology, hardware specs, raw JSON links, and limitations are documented in [docs/benchmarks.md](docs/benchmarks.md) and summarized in [docs/cv-claims.md](docs/cv-claims.md).

- **Strong scaling (3.2 billion photons, 64 batches, 1/2/4/8 workers):** Median end-to-end campaign time dropped from **24.90 s** (1 worker) to **5.95 s** (4 workers, **4.18×** speedup), then rose to **6.46 s** at 8 workers due to shared-host contention on an 8-physical-core laptop. All 16 runs reproduced identical photon counts.

![Measured worker scaling speedup](docs/validation/scaling-speedup.png)

- **Queue-wait latency (`BLPOP` vs. 2 s polling, 200 jobs at 0.5 s spacing, 1 worker):** Replacing `LPOP` + `sleep(2)` with blocking `BLPOP` (`timeout=5 s`, `socket_timeout=10 s`) reduced median server queue wait (`started_at - created_at`) from **1,049.74 ms** to **11.08 ms** (~94.7× lower) and P99 queue wait from **1,979.56 ms** to **21.54 ms** (~91.9× lower).

## 📡 API Reference

### Health

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Basic liveness check |
| `GET` | `/health/db` | Verifies PostgreSQL connectivity |
| `GET` | `/health/redis` | Verifies Redis connectivity |

### Jobs

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/jobs` | Submit a new job |
| `GET` | `/jobs/{job_id}` | Retrieve job status and result |

Interactive documentation is available at **http://localhost:8000/docs**.

### Campaigns

`POST /campaigns` splits a photon attenuation simulation into independently seeded jobs. Supply integer `total_photons` and `n_batches` (1–1,000). Each batch must have 1–50,000,000 photons. The earliest batch indices receive any remainder. Optional fields are `name`, `job_type` (currently `monte_carlo_attenuation`), `params` (thickness in cm and mu per cm, both default to 1), and an unsigned 64-bit `root_seed`. Omit the seed to generate one. The 201 response returns the campaign ID, root seed and batch count. Preserve the seed as an exact integer for replay.

```powershell
$body = '{"total_photons":1003,"n_batches":4,"root_seed":42,"params":{"thickness":2,"mu":0.5}}'
$campaign = Invoke-RestMethod -Method Post -Uri http://localhost:8000/campaigns -ContentType application/json -Body $body
Invoke-RestMethod -Uri "http://localhost:8000/campaigns/$($campaign.id)?include_jobs=true" | ConvertTo-Json -Depth 5
```

Poll `GET /campaigns/{id}` for `progress.completed`, `progress.total`, `status`, `partial` and `aggregate`. Status advances from queued through running to completed. A failed batch makes the campaign failed. Partial aggregates count only finished, successful batches. Before the first completion, counts are zero and the sampled fraction, standard error and z-score are null. The analytic transmission is available immediately. Pass `include_jobs=true` to see each job ID, batch index and status.

Repeat a campaign with the same root seed, parameters, total and batch count to reproduce the counts in the same NumPy environment, regardless of worker order. Invalid submissions return 422 and unknown campaign IDs return 404. Database creation is atomic. If Redis fails after the commit, the 500 response includes the persisted campaign ID. Some jobs may already be queued. Resubmitting creates another campaign.

### Submit a job

```bash
curl -X POST http://localhost:8000/jobs \
  -H "Content-Type: application/json" \
  -d '{"job_type": "matrix_stats", "input_data": {"size": 500}}'
```

**Response** `201 Created`

```json
{
  "id": 1,
  "job_type": "matrix_stats",
  "status": "queued",
  "input_data": {"size": 500},
  "result": null,
  "error_message": null,
  "created_at": "2026-10-04T14:00:00Z",
  "started_at": null,
  "completed_at": null
}
```

### Poll for results

```bash
curl http://localhost:8000/jobs/1
```

**Response** (after the worker completes the job)

```json
{
  "id": 1,
  "job_type": "matrix_stats",
  "status": "completed",
  "input_data": {"size": 500},
  "result": {
    "shape": [500, 500],
    "mean": 0.499987,
    "std": 0.288654,
    "min": 0.000032,
    "max": 0.999981,
    "sum": 124996.75
  },
  "error_message": null,
  "created_at": "2026-10-04T14:00:00Z",
  "started_at": "2026-10-04T14:00:01Z",
  "completed_at": "2026-10-04T14:00:01Z"
}
```

## 🔄 Job Lifecycle

```mermaid
stateDiagram-v2
    [*] --> queued: POST /jobs
    queued --> running: worker claims job (atomic)
    running --> completed: computation succeeds
    running --> queued: failure, retry_count < 3
    running --> failed: failure, retries exhausted
    running --> queued: stale recovery (> 10 min)
    completed --> [*]
    failed --> [*]
```

| Status | Meaning |
|---|---|
| `queued` | Waiting in the Redis queue |
| `running` | Claimed by a worker, computation in progress |
| `completed` | Computation finished successfully |
| `failed` | Exceeded maximum retries |

**Step by step**

1. `POST /jobs` inserts the job into PostgreSQL (`queued`) and pushes its ID to Redis (`RPUSH`).
2. A worker blocks on Redis (`BLPOP`, 5 s timeout) and wakes immediately when a job ID is pushed.
3. The worker atomically claims the job in PostgreSQL (`queued → running`).
4. NumPy runs the computation.
5. **Success:** status becomes `completed` and the result is written to PostgreSQL.
6. **Failure:** `retry_count` is incremented and the job is re-enqueued, up to 3 retries. After that the status becomes `failed`.
7. `GET /jobs/{id}` returns the current status, result, error, and timestamps at any point.

## 🛡️ Reliability

| Guarantee | How it works |
|---|---|
| **Exactly-once execution** | The claim is a conditional SQL `UPDATE … WHERE status = 'queued'`. If two workers race on the same job, only one sees `rowcount == 1`; the other skips it cleanly. |
| **Bounded retries** | On failure, `retry_count` is incremented and the job is re-enqueued. After `MAX_RETRIES = 3` it moves permanently to `failed` and is never re-queued. |
| **Crash recovery** | `app/recovery.py` exposes `find_stale_jobs()` and `recover_stale_job()`. A job is stale if it has been `running` for over 10 minutes with no `completed_at`, typically because a worker crashed. Recovery resets it to `queued` and re-enqueues it. |
| **Durable state** | Redis holds only IDs. All job data lives in PostgreSQL. |

## 🧰 Technology Stack

| Layer | Technology |
|---|---|
| API framework | FastAPI 0.141 + Uvicorn |
| Database | PostgreSQL 16 (SQLAlchemy 2.x, Psycopg 3) |
| Queue | Redis 7 |
| Configuration | pydantic-settings |
| Scientific computation | NumPy |
| Frontend | Web UI served alongside the API |
| Testing | pytest, httpx, FastAPI TestClient |
| Containerisation | Docker, Docker Compose |
| CI | GitHub Actions |
| Language | Python 3.13 |

## ✅ Testing & CI

Tests require a running PostgreSQL instance. Redis is mocked in all tests.

```bash
pytest -v
```

The suite contains **214 tests** across 13 files:

| File | Scope |
|---|---|
| `tests/test_api.py` | Job API endpoint integration tests |
| `tests/test_compute.py` | Matrix and dataset computation unit tests |
| `tests/test_monte_carlo.py` | Monte Carlo attenuation physics, edge cases, and reproducibility |
| `tests/test_campaigns.py` | Batch splitting, `SeedSequence` parity, and count aggregation |
| `tests/test_campaign_schema.py` | Campaign foreign-key and schema constraints |
| `tests/test_campaign_api.py` | Campaign endpoints, order-invariant reproducibility, and error paths |
| `tests/test_worker.py` | Worker lifecycle, `BLPOP` loop, and retry logic |
| `tests/test_queue_recovery.py` | Queue operations (`LPOP`/`BLPOP`), `socket_timeout`, and stale recovery |
| `tests/test_scaling_benchmark.py` | Scaling harness unit tests |
| `tests/test_plot_scaling.py` | Scaling summary and plot generation tests |
| `tests/test_latency_benchmark.py` | Latency percentile and harness tests |
| `tests/test_ui.py` | Static web UI serving smoke tests |
| `tests/test_validation_scripts.py` | `1/√N` slope fit, `z`-score summary, and validation plot tests |

CI runs the full suite on every push and pull request to `main` via GitHub Actions (`.github/workflows/ci.yml`).

## 📂 Project Structure

```
COMPUTEGRID/
├── alembic/               # Database schema migrations (baseline + campaigns)
├── app/
│   ├── main.py            # FastAPI app, health endpoints, static UI mount
│   ├── config.py          # pydantic-settings configuration
│   ├── database.py        # SQLAlchemy engine, session factory, get_db()
│   ├── models.py          # Campaign and Job ORM models
│   ├── schemas.py         # Pydantic request/response schemas
│   ├── redis_client.py    # Redis client singleton (socket_timeout > BLPOP)
│   ├── queue.py           # enqueue_job() / dequeue_job() / dequeue_job_blocking()
│   ├── compute.py         # Scientific workloads (including Monte Carlo) & dispatch
│   ├── campaigns.py       # Batch splitting and count-based aggregation
│   ├── recovery.py        # Stale-job detection and recovery
│   ├── worker.py          # Worker process: BLPOP → claim → compute → persist
│   ├── routers/
│   │   ├── jobs.py        # POST /jobs, GET /jobs/{id}
│   │   └── campaigns.py   # POST /campaigns, GET /campaigns/{id}
│   └── static/
│       └── index.html     # Zero-dependency web UI + Beer–Lambert SVG scan plot
├── benchmarks/            # Scaling & BLPOP latency harnesses + raw JSON results
├── validation/            # 1/sqrt(N) and z-score validation scripts + raw JSON
├── tests/                 # 214 pytest unit & integration tests
├── docs/
│   ├── benchmarks.md      # Scaling & BLPOP latency methodology, results, limits
│   ├── cv-claims.md       # Verified claims ledger with committed evidence links
│   ├── devlog/            # Daily engineering logs
│   ├── screenshots/       # README UI screenshots
│   └── validation/        # Scaling and statistical validation PNG plots
├── .github/workflows/ci.yml
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

## 🗺️ Roadmap

- [x] **Database migrations:** Alembic manages the jobs baseline and campaign schema.
- [x] **Monte Carlo workload & campaigns:** seeded photon-attenuation workload (`SeedSequence`), parallel batch campaigns, and statistical validation plots.
- [x] **Blocking Redis dequeue (`BLPOP`):** replaced 2 s polling sleep with blocking `BLPOP` and verified before/after latency.
- [x] **UI enhancements:** Monte Carlo workload card and interactive Beer–Lambert thickness-scan SVG chart.
- [ ] **Production deployment:** secrets management, non-root Docker user, reverse proxy, TLS
- [ ] **Horizontal scaling:** workload-aware distribution across multiple machines
- [ ] **Observability:** structured logging, metrics, distributed tracing
- [ ] **Transactional outbox:** stronger PostgreSQL/Redis consistency to close the window between DB commit and Redis enqueue (and pop-before-claim recovery)

---

<div align="center">

Built with FastAPI · PostgreSQL · Redis · NumPy

</div>
