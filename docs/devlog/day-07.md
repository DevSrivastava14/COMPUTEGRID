# Day 07: Blocking dequeue with BLPOP (2026-12-26)

**Phase:** 4 (Polling fix, before/after) | **Branch:** `main` | **Status:** Closed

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

- [x] Baseline and after latency measurements are collected with the same script (`benchmarks/run_latency.py`) and identical parameters (job count, submission interval, workload, 1 worker), with hardware and Docker limits recorded.
- [x] `dequeue_job_blocking(timeout)` is implemented in `app/queue.py` (preserving `dequeue_job()`), `app/worker.py` uses `BLPOP` with a finite timeout and compatible Redis `socket_timeout`, and shutdown behavior is preserved.
- [x] Tests model `blpop` returning `(queue_key, job_id)` or `None`, cover both the timeout path and the immediate-job path, and the full suite (191 baseline + new tests) passes.
- [x] `docs/benchmarks.md` documents the before/after P50/P95/P99 comparison, method, caveats, and the pop-before-claim crash limitation (without implementing the recovery fix unless requested).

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
- `e388ba4` `docs(benchmarks): document BLPOP before/after latency and pop-before-claim limit`

## Explanation

### Big picture

ComputeGrid sits between HTTP job submission (`POST /jobs`), a Redis queue (`computegrid:jobs`), and independent worker processes that claim jobs in PostgreSQL and run NumPy workloads. Before today, an idle worker asked Redis for work with non-blocking `LPOP` and then slept for 2 seconds whenever the queue was empty. That sleep created a **latency floor**: even a sub-millisecond job waited ~1 second on average (and up to 2 seconds) just to be noticed.

In scientific and CERN-style distributed computing, latency matters whenever users run interactive checks, short calibration jobs, or many small tasks in a pipeline. Today we replaced the 2-second sleep with Redis `BLPOP` (blocking pop) and proved the change with matched before/after percentile measurements—turning a known limitation from the ComputeGrid paper into a verified engineering result.

### Concepts

- **Polling vs. blocking I/O (and the latency floor):**
  - *Analogy:* Polling is checking your mailbox every 2 hours—even if a letter arrives 1 minute after you checked, it sits there for 1 hour 59 minutes. Blocking is waiting by the mail slot until an envelope drops in, then grabbing it immediately.
  - *Definition:* **Polling** repeatedly issues non-blocking checks separated by a sleep interval $T$. Arrivals during the sleep wait uniformly in $[0, T)$, giving an expected wait of $T/2$ and a worst-case wait of $T$. **Blocking I/O** suspends the caller inside the OS/socket until data arrives or a timeout expires.
  - *Worked example from today:* With $T = 2{,}000\text{ ms}$ and jobs arriving every $500\text{ ms}$, four jobs arrived during each sleep window. Theory predicts P50 $\approx 1{,}000\text{ ms}$ and P95 $\approx 1{,}900\text{ ms}$. Our real baseline measured P50 = **1,049.74 ms** and P95 = **1,936.91 ms**. Switching to `BLPOP` dropped P50 to **11.08 ms** and P95 to **16.45 ms**.

- **`BLPOP` semantics, finite timeout, and the `redis-py` `socket_timeout` gotcha:**
  - *Definition:* Redis `BLPOP key timeout` removes and returns the first element of a list as `(key, value)` as soon as one exists; if the list is empty, Redis holds the connection open until either an item is pushed or `timeout` seconds pass (returning `None`).
  - *Why finite timeout (`5 s`, not `0`)?* `timeout=0` blocks forever. A finite timeout guarantees the worker wakes up periodically to check `stop_event` (e.g., on `SIGTERM` during `docker compose stop`), keeping shutdown clean.
  - *The `socket_timeout` gotcha:* `redis-py`'s TCP `socket_timeout` limits how long the Python client will wait for *any* reply from Redis. If `socket_timeout <= blpop_timeout`, an idle queue raises `redis.exceptions.TimeoutError` instead of returning `None`. Setting `REDIS_SOCKET_TIMEOUT_SECONDS = 10` strictly above `BLPOP_TIMEOUT_SECONDS = 5` prevents spurious timeouts while still catching dead TCP connections.

- **Percentiles (P50 / P95 / P99) and latency breakdown:**
  - *Analogy:* If 99 people wait 10 ms in line and 1 person waits 2,000 ms, the average (30 ms) hides the bad experience of that 1 person.
  - *Definition:* **P50** (median) is the value 50% of requests finish under; **P95** and **P99** measure **tail latency** (the slowest 5% and 1%). Splitting **queue wait** (`started_at - created_at`) from **compute time** (`runtime_seconds`) proves the speedup came from queueing, not faster math.
  - *Worked example from today:* Compute P50 stayed flat (**0.26 ms** before vs. **0.30 ms** after), while queue wait P99 dropped from **1,979.56 ms** to **21.54 ms** (~92× lower). One post-`BLPOP` outlier hit 137.16 ms—visible in `max` even though P99 was 21.54 ms.

- **Correctness vs. latency (and the pop-before-claim crash window):**
  - *Definition:* Redis `BLPOP` only delivers a job ID faster; it does **not** guarantee exactly-once execution. Correctness still lives in PostgreSQL's atomic `UPDATE jobs SET status='running' WHERE id=:id AND status='queued'`.
  - *Limitation:* If a worker crashes *after* `BLPOP` removes the ID from Redis and *before* `claim_job()` runs in PostgreSQL, the job stays `status='queued'` in PostgreSQL with no entry left in Redis. `app/recovery.py` only scans stale `running` jobs, so that job would remain stranded until a `queued`-job sweep or Redis `BLMOVE`/Streams acknowledgment mechanism is added.

### Code walkthrough

- [`benchmarks/run_latency.py`](../../benchmarks/run_latency.py): Runs an isolated Compose stack (1 worker, 3 warm-ups, 200 tiny `monte_carlo_attenuation` jobs spaced 0.5 s apart). Uses a single-threaded pacing + polling loop (`run_latency_series`) so slow baseline jobs do not delay subsequent submissions, computes linear-interpolated P50/P95/P99 in pure stdlib (`percentile`, `summarize_samples`), and records full hardware/Docker metadata. *Alternative rejected:* submitting all 200 jobs at once—that would keep the queue full so the worker would never enter the 2 s sleep and the benchmark would miss the polling floor completely.
- [`app/redis_client.py`](../../app/redis_client.py): Sets `REDIS_SOCKET_TIMEOUT_SECONDS = 10` on `redis_client`. *Alternative rejected:* leaving `socket_timeout=None` (works for `BLPOP`, but a silently dropped TCP socket could hang a worker indefinitely).
- [`app/queue.py`](../../app/queue.py): Adds `BLPOP_TIMEOUT_SECONDS = 5` and `dequeue_job_blocking(timeout=5)` while keeping `dequeue_job()` intact for backward compatibility. Unpacks `(queue_key, raw_job_id)` and rejects `timeout <= 0` with `ValueError` so workers cannot accidentally block forever.
- [`app/worker.py`](../../app/worker.py): Switches `run_worker()` to call `dequeue_job_blocking(timeout=blpop_timeout)`, accepts an optional `stop_event: threading.Event`, registers a `SIGTERM` handler in `__main__`, and preserves `"Worker started."` in the startup log so `run_scaling.py` and `run_latency.py` keep detecting worker readiness.
- [`tests/conftest.py`](../../tests/conftest.py), [`tests/test_queue_recovery.py`](../../tests/test_queue_recovery.py), [`tests/test_worker.py`](../../tests/test_worker.py), [`tests/test_latency_benchmark.py`](../../tests/test_latency_benchmark.py): Mock `blpop` returning `(JOB_QUEUE_KEY, "42")` or `None`, assert `socket_timeout > BLPOP_TIMEOUT_SECONDS`, test both the immediate-job and timeout paths in `run_worker()`, and unit-test percentile math and harness error handling.

### How to verify it yourself

```powershell
# 1. Run focused queue, worker, and latency-harness tests
$env:DB_NAME='computegrid_test'
.venv\Scripts\python.exe -m pytest tests/test_queue_recovery.py tests/test_worker.py tests/test_latency_benchmark.py -q

# 2. Run the full test suite (207 tests)
.venv\Scripts\python.exe -m pytest -q

# 3. Re-run the live post-BLPOP latency benchmark (requires Docker Desktop)
.venv\Scripts\python.exe -m benchmarks.run_latency --label after --jobs 20 --warmups 2
```

### Interview questions I can now answer

1. **Why did you switch from `LPOP` + `sleep(2)` to `BLPOP`, and how did you prove it helped?**
   *Model answer:* Polling every 2 s created a ~1 s median / ~2 s P99 queue-wait floor for sparse arrivals. Switching to `BLPOP` (`timeout=5 s`) let Redis wake the worker immediately on `RPUSH`. Using the same 200-job benchmark at 0.5 s spacing, server queue-wait P50 dropped from 1,049.74 ms to 11.08 ms (~95×) and P99 from 1,979.56 ms to 21.54 ms (~92×).
2. **Why not pass `timeout=0` to `BLPOP` so it blocks indefinitely?**
   *Model answer:* With `timeout=0`, a worker blocked in `BLPOP` wouldn't periodically return to Python to check its shutdown event on `SIGTERM`. A 5 s timeout keeps idle CPU/network near zero while guaranteeing clean shutdown within seconds.
3. **What `redis-py` bug can happen with `BLPOP` if you aren't careful with timeouts?**
   *Model answer:* If `socket_timeout <= blpop_timeout`, the client socket times out before Redis finishes waiting, raising `redis.exceptions.TimeoutError` on every idle cycle. We set `socket_timeout=10` > `BLPOP_TIMEOUT_SECONDS=5` and enforce that invariant in a unit test.
4. **Does `BLPOP` make job delivery reliable if a worker crashes?**
   *Model answer:* No—`BLPOP` improves latency, not durability. Concurrency safety still lives in PostgreSQL's atomic `UPDATE ... WHERE status='queued'`. If a worker crashes *between* `BLPOP` and the DB claim, the job stays `queued` in Postgres but is gone from Redis, and current stale-job recovery only scans `running` jobs. Fixing that requires either a `queued`-job reconciliation sweep or `BLMOVE` / Redis Streams with consumer acknowledgments.

### Gotchas

- **Test database vs. pre-Alembic local DB:** The default `.env` points at `computegrid` (which predates Alembic migrations), causing 81 DB tests to fail with `UndefinedTable: relation "campaigns" does not exist`. Running tests against a fresh migrated `computegrid_test` database (`$env:DB_NAME='computegrid_test'`) kept all 207 tests green without touching the existing database.
- **Startup log contract:** `benchmarks/run_scaling.py` and `benchmarks/run_latency.py` detect worker readiness by matching `"Worker started."` in container logs—updating `run_worker()`'s log message required preserving that exact substring.
- **Benchmark teardown on early error:** Guarded `compose("down", ...)` with `stack_started` in `run_latency.py` so a pre-startup failure (like Docker Desktop being stopped) reports the real error cleanly instead of masking it with a secondary `docker compose down` error.

## Measured results

- **Hardware (both runs):** Windows 11 (`10.0.26300`), 13th Gen Intel Core i5-13420H (8 physical / 12 logical cores), 16,857,817,088 bytes RAM; Docker 12 CPUs / 8,166,977,536 bytes memory.
- **Conditions:** 1 worker, 3 warm-ups, 200 `monte_carlo_attenuation` jobs (`n_photons=1000`, `thickness=2.0`, `mu=0.5`, `seed=42`) submitted every 0.5 s, 20 ms client poll.
- **Baseline (`2 s` polling):** Queue wait P50 = `1049.74 ms`, P95 = `1936.91 ms`, P99 = `1979.56 ms`; client total P50 = `1095.89 ms`, P95 = `2001.27 ms`, P99 = `2079.54 ms`. (`benchmarks/results/latency-baseline-20261226T144319381027Z.json`)
- **After (`BLPOP`, `timeout=5 s`, `socket_timeout=10 s`):** Queue wait P50 = `11.08 ms`, P95 = `16.45 ms`, P99 = `21.54 ms`; client total P50 = `82.53 ms`, P95 = `116.74 ms`, P99 = `126.77 ms`. (`benchmarks/results/latency-after-20261226T175610854638Z.json`)
- **Tests:** 207 passed, 2 warnings against `computegrid_test` at Alembic head.

## Problems & decisions

- **Worked directly on `main`:** Per Dev's preference, deleted the empty `perf/phase-4-blpop` branch and committed all Phase 4 layers directly to `main`.
- **Pre-Alembic local DB:** Local `.env` still points at the pre-Alembic `computegrid` database, so tests were run against a fresh migrated `computegrid_test` database (`$env:DB_NAME='computegrid_test'`), leaving `computegrid` untouched.
- **Pop-before-claim crash window:** Documented in `docs/benchmarks.md` with proposed fixes (`queued`-job reconciliation sweep or `BLMOVE`/Redis Streams), intentionally not implemented in Phase 4.

## Carry-over

- None for Phase 4 (all acceptance criteria met). Pre-Alembic adoption of existing local `computegrid` DB remains in `PROGRESS.md`.

## Ideas for later

- Add a `queued`-job reconciliation sweep (or `BLMOVE` / Redis Streams consumer groups) to close the pop-before-claim crash window.

## Glossary

- **Polling:** Repeatedly checking a resource on a timer; introduces a wait up to the poll interval.
- **Blocking I/O (`BLPOP`):** Waiting on a socket/command until data arrives or a finite timeout expires.
- **Socket timeout (`socket_timeout`):** Client-side TCP read deadline; must exceed `BLPOP`'s server-side timeout.
- **Tail latency (P95 / P99):** The latency threshold under which 95% or 99% of requests finish; exposes worst-case delays hidden by averages.
- **Pop-before-claim window:** The brief interval after a worker pops a job ID from Redis and before it atomically claims the row in PostgreSQL.
