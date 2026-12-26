# Day 07: Blocking dequeue with BLPOP (2026-12-26)

**Phase:** 4 (Polling fix, before/after) | **Branch:** `main` | **Status:** In progress

## Plan

**Goal:** Replace the worker's 2-second Redis polling sleep with blocking `BLPOP` and prove the queue-wait latency improvement with matched before/after percentile measurements.

### Tasks by layer

| Layer | Expected files | Work |
|---|---|---|
| Benchmarks (baseline) | `benchmarks/run_latency.py`, `tests/test_latency_benchmark.py`, `benchmarks/results/latency-baseline-<timestamp>.json` | Build a cross-platform latency benchmark harness (isolated Compose stack, 1 worker, ~200 tiny jobs submitted at 0.5 s spacing) recording server-side queue wait (`started_at - created_at`), client-side total latency, P50/P95/P99 summaries, and hardware inventory. Run it **before** modifying worker code and commit the baseline JSON. |
| Service / queue / worker | `app/redis_client.py`, `app/queue.py`, `app/worker.py`, `tests/conftest.py`, `tests/test_queue_recovery.py`, `tests/test_worker.py` | Add `dequeue_job_blocking(timeout)` to `app/queue.py` (keeping `dequeue_job()`), verify/configure a compatible Redis `socket_timeout` (> `BLPOP` timeout), switch `run_worker()` to block on `BLPOP` with a finite timeout so shutdown remains responsive, update `mock_redis` for `blpop`, and add tests for timeout and immediate-job paths. |
| Benchmarks (after) | `benchmarks/results/latency-after-<timestamp>.json` | Rerun `benchmarks/run_latency.py` with identical parameters against the `BLPOP` worker and commit the raw JSON. |
| Docs | `docs/benchmarks.md`, `PROGRESS.md`, `docs/devlog/day-07.md` | Document the before/after P50/P95/P99 comparison table, method, caveats, and the pop-before-claim crash limitation with a proposed fix. |

### Planned commits

1. `bench(latency): add latency benchmark harness and baseline measurement`
2. `feat(worker): block on Redis with BLPOP instead of 2s polling`
3. `bench(latency): record post-BLPOP latency measurement`
4. `docs(benchmarks): document BLPOP before/after latency and pop-before-claim limit`

### Acceptance criteria

- [ ] Baseline and after latency measurements are collected with the same script (`benchmarks/run_latency.py`) and identical parameters (job count, submission interval, workload, 1 worker), with hardware and Docker limits recorded.
- [ ] `dequeue_job_blocking(timeout)` is implemented in `app/queue.py` (preserving `dequeue_job()`), `app/worker.py` uses `BLPOP` with a finite timeout and compatible Redis `socket_timeout`, and shutdown behavior is preserved.
- [ ] Tests model `blpop` returning `(queue_key, job_id)` or `None`, cover both the timeout path and the immediate-job path, and the full suite (191 baseline + new tests) passes.
- [ ] `docs/benchmarks.md` documents the before/after P50/P95/P99 comparison, method, caveats, and the pop-before-claim crash limitation (without implementing the recovery fix unless requested).

### Concepts today

- **Polling vs. blocking I/O:** Why a 2-second sleep creates a latency floor when jobs arrive just after an empty poll.
- **Redis `BLPOP` & `socket_timeout`:** Blocking pop semantics, finite timeouts for responsive shutdown, and why the client's `socket_timeout` must exceed the `BLPOP` timeout.
- **Percentiles (P50/P95/P99) and latency breakdown:** Why averages hide tail latency, and separating queue wait from compute time.
- **Correctness vs. latency:** Why safety still lives in PostgreSQL's atomic `UPDATE ... WHERE status='queued'`, and the pop-before-claim crash window.

### Risks / inspect first

- **Redis `socket_timeout`:** `app/redis_client.py` currently leaves `socket_timeout` unset (`None`). If we set an explicit `socket_timeout`, it must be strictly larger than the `BLPOP` timeout (e.g., `socket_timeout=10` for `BLPOP` timeout `5`) so idle waits do not raise `redis.exceptions.TimeoutError`.
- **Log contract with `run_scaling.py`:** `benchmarks/run_scaling.py` checks for `"Worker started."` in worker logs to detect readiness; keep that exact substring in `run_worker()`.
- **Timestamp precision & clocks:** `Job.created_at` (`func.now()` in Postgres) and `Job.started_at` (`datetime.now(timezone.utc)` in worker) both store microsecond `TIMESTAMPTZ` and share the Docker VM clock; record both server queue wait and client-side end-to-end latency.
- **Runtime:** Submitting 200 jobs at 0.5 s intervals takes ~100 s per run (~3–4 minutes total for before + after including Compose startup). Docker Desktop must be running.

### Estimated time

2–2.5 hours.

## Done

- **Layer 1 (Benchmarks — baseline):** Added `benchmarks/run_latency.py` and 8 unit tests in `tests/test_latency_benchmark.py`; ran the 200-job baseline against the existing 2 s polling worker in an isolated Compose stack (`benchmarks/results/latency-baseline-20261226T144319381027Z.json`).
- **Layer 2 (Service / queue / worker):** Configured `REDIS_SOCKET_TIMEOUT_SECONDS = 10` in `app/redis_client.py`, added `dequeue_job_blocking(timeout=5)` in `app/queue.py` (preserving `dequeue_job()`), switched `run_worker()` in `app/worker.py` to block on `BLPOP` with `stop_event` / `SIGTERM` graceful shutdown, updated `tests/conftest.py`, and added 8 tests covering `blpop`, `socket_timeout`, and both worker loop paths (`tests/test_queue_recovery.py`, `tests/test_worker.py`).
- **Layer 3 (Benchmarks — after):** Reran `benchmarks/run_latency.py --label after` with identical parameters (`benchmarks/results/latency-after-20261226T175610854638Z.json`).
- **Layer 4 (Docs):** Documented the before/after P50/P95/P99 table, method, caveats, and the pop-before-claim crash limitation in `docs/benchmarks.md`; updated `PROGRESS.md`.

## Commits

- `feb5823` `bench(latency): add latency benchmark harness and baseline measurement`
- `4560b89` `feat(worker): block on Redis with BLPOP instead of 2s polling`
- `1bbfaed` `bench(latency): record post-BLPOP latency measurement`

## Explanation

### Big picture

### Concepts

### Code walkthrough

### How to verify it yourself

### Interview questions I can now answer

### Gotchas

## Measured results

- **Hardware (both runs):** Windows 11 (`10.0.26300`), 13th Gen Intel Core i5-13420H (8 physical / 12 logical cores), 16,857,817,088 bytes RAM; Docker 12 CPUs / 8,166,977,536 bytes memory.
- **Conditions:** 1 worker, 3 warm-ups, 200 `monte_carlo_attenuation` jobs (`n_photons=1000`, `thickness=2.0`, `mu=0.5`, `seed=42`) submitted every 0.5 s, 20 ms client poll.
- **Baseline (`2 s` polling):** Queue wait P50 = `1049.74 ms`, P95 = `1936.91 ms`, P99 = `1979.56 ms`; client total P50 = `1095.89 ms`, P95 = `2001.27 ms`, P99 = `2079.54 ms`. (`benchmarks/results/latency-baseline-20261226T144319381027Z.json`)
- **After (`BLPOP`, `timeout=5 s`, `socket_timeout=10 s`):** Queue wait P50 = `11.08 ms`, P95 = `16.45 ms`, P99 = `21.54 ms`; client total P50 = `82.53 ms`, P95 = `116.74 ms`, P99 = `126.77 ms`. (`benchmarks/results/latency-after-20261226T175610854638Z.json`)
- **Tests:** 207 passed, 2 warnings against `computegrid_test` at Alembic head.

## Problems & decisions

## Carry-over

## Ideas for later
