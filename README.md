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
![Tests](https://img.shields.io/badge/tests-117%20passing-brightgreen)

<br>

<img src="docs/screenshots/ui-home.png" alt="ComputeGrid web UI" width="900">

</div>

---

## 📑 Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Web UI](#-web-ui)
- [Architecture](#-architecture)
- [Quick Start](#-quick-start)
- [Scientific Workloads](#-scientific-workloads)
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
| ✅ | **CI** | GitHub Actions runs all 117 tests on every push and pull request to `main` |

## 🖥️ Web UI

ComputeGrid ships with a web interface for submitting jobs and inspecting results without touching `curl`.

### 1 · Choose a workload
Pick Matrix Statistics, Matrix Multiplication, or Data Statistics.

![Select a workload](docs/screenshots/ui-home.png)

### 2 · Configure and dispatch
Set the problem size (10 to 1000) and submit the job.

![Configure parameters and dispatch](docs/screenshots/ui-configure.png)

### 3 · Watch it complete
Live job status, result metrics, job ID, workload, size, and submission time.

![Completed job result](docs/screenshots/ui-result.png)

**What the UI gives you**

- **Workload picker** with a description and a rough runtime estimate for each job type
- **Parameter controls**: a slider plus a numeric input for the problem size
- **Live results panel** that shows job status (`queued` → `running` → `completed`) and the computed metrics
- **Expected result fields** and a **pipeline view** (`POST /jobs → PostgreSQL → Redis queue → Worker → NumPy → PostgreSQL`) so you can see exactly what happens to your job
- **API status indicator** in the header

## 🏗️ Architecture

```mermaid
flowchart LR
    C([Client / Web UI]) -->|POST /jobs| API[FastAPI :8000]
    C -->|GET /jobs/id| API
    API -->|1. insert job: queued| PG[(PostgreSQL)]
    API -->|2. RPUSH job ID| R[(Redis queue)]
    R -->|LPOP job ID| W1[Worker 1]
    R -->|LPOP job ID| W2[Worker N]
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
2. A worker polls Redis every 2 seconds (`LPOP`).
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

The suite contains **117 tests** across four files:

| File | Scope |
|---|---|
| `tests/test_api.py` | API endpoint integration tests |
| `tests/test_compute.py` | Scientific computation unit tests |
| `tests/test_worker.py` | Worker lifecycle and retry logic |
| `tests/test_queue_recovery.py` | Queue operations and stale-job recovery |

CI runs the full suite on every push and pull request to `main` via GitHub Actions (`.github/workflows/ci.yml`).

## 📂 Project Structure

```
COMPUTEGRID/
├── app/
│   ├── main.py            # FastAPI app, lifespan, health endpoints
│   ├── config.py          # pydantic-settings configuration
│   ├── database.py        # SQLAlchemy engine, session factory, get_db()
│   ├── models.py          # Job ORM model
│   ├── schemas.py         # Pydantic request/response schemas
│   ├── redis_client.py    # Redis client singleton
│   ├── queue.py           # enqueue_job() / dequeue_job()
│   ├── compute.py         # Scientific workloads and dispatch table
│   ├── recovery.py        # Stale-job detection and recovery
│   ├── worker.py          # Worker process: poll → claim → compute → persist
│   └── routers/
│       └── jobs.py        # POST /jobs, GET /jobs/{id}
├── tests/
│   ├── conftest.py        # db_session, client, mock_redis fixtures
│   ├── test_api.py
│   ├── test_compute.py
│   ├── test_worker.py
│   └── test_queue_recovery.py
├── docs/
│   └── screenshots/       # README images
├── .github/
│   └── workflows/
│       └── ci.yml         # GitHub Actions CI
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── README.md
```

## 🗺️ Roadmap

- [x] **Database migrations:** Alembic manages the jobs baseline and campaign schema.
- [ ] **More workloads:** expand the compute dispatch table (FFT, linear solvers, Monte Carlo, etc.)
- [ ] **UI enhancements:** job history, auto-refreshing status, and result charts
- [ ] **Production deployment:** secrets management, non-root Docker user, reverse proxy, TLS
- [ ] **Horizontal scaling:** workload-aware distribution across multiple machines
- [ ] **Observability:** structured logging, metrics, distributed tracing
- [ ] **Transactional outbox:** stronger PostgreSQL/Redis consistency to close the window between DB commit and Redis enqueue

---

<div align="center">

Built with FastAPI · PostgreSQL · Redis · NumPy

</div>
