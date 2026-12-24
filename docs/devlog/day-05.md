# Day 05 — Build the worker-scaling benchmark (2026-12-24)

**Phase:** 3 | **Branch:** `main` | **Status:** Closed on 2026-12-24

## Plan

Build a cross-platform Python command that runs the same attenuation campaign at different worker counts and records enough evidence to reproduce each measurement. Day 5 ends with a smoke test. Day 6 runs the full experiment and produces the speedup and efficiency plots.

### Layers and planned commits

| Layer | Expected files | Work and commit preview |
|---|---|---|
| Worker configuration | `docker-compose.yml` | Set `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS` and `MKL_NUM_THREADS` to 1 in worker containers. Verify the resolved Compose configuration and environment in a running worker. `build(worker): limit numerical library threads for scaling runs` |
| Benchmark and tests | `benchmarks/run_scaling.py`, `tests/test_scaling_benchmark.py`, `requirements-dev.txt` if a host measurement requires a helper | Scale an isolated Compose project, confirm the requested workers and API are ready, submit seeded campaigns, and persist parameters, hardware, timestamps and raw results. Test warm-up exclusion, accurate photon accounting, timeouts and failed campaigns. `bench(scaling): add reproducible worker scaling harness` |
| Usage and smoke evidence | `docs/benchmarks.md`, `docs/devlog/day-05.md`, `PROGRESS.md`, `benchmarks/results/scaling-<timestamp>.json` | Document the command, calibration procedure, timing boundaries and environment. Record a small live run clearly labelled as a smoke test. `docs(benchmarks): record scaling smoke test and procedure` |

### Acceptance criteria

- [x] The command accepts stable defaults of 1, 2, 4 and 8 workers, 64 batches and three measured repeats. For each worker count, discard one completed warm-up before the measured campaigns. Keep total photons, batches, root seed, thickness and mu fixed across configurations.
- [x] Start a monotonic client timer immediately before POST and stop it at the first observed completed GET. Record the polling interval. After stopping the timer, retrieve job timestamps via the existing job endpoints, including the last server-side completion. Keep client and server clocks separate.
- [x] Validate every completed campaign against its expected photon total and fixed-seed counts. A timeout, failed batch or unexpected replica count must be visible and excluded from successful timings.
- [x] Write raw samples to timestamped JSON with exact arguments, per-run campaign IDs, worker counts, CPU model, physical and logical core counts, host RAM and OS, and Docker CPU and memory limits. Confirm the smoke artifact can be read back.
- [x] Smoke-run at 1 and 2 workers with small inputs. Separately calibrate a representative batch toward seconds of compute using the job's reported runtime. Respect the 50-million-photon limit per batch and record the measured limitation if even the largest supported batch is too short.
- [x] Run focused tests and the full suite from the Day 4 baseline of 174, push verified commits directly to main and check CI.

### Concepts

- Strong scaling holds the scientific workload fixed while varying worker count.
- A warm-up exercises startup paths before timing repeat runs.
- Worker thread limits reduce competition from nested numerical-library threads.
- The client observes completion at a poll. Server timestamps help distinguish that delay from actual job execution.

### Risks and first checks

The existing worker service already supports replicas because it has neither a fixed container name nor a published port. Use a separate Compose project and volume so benchmark jobs have a dedicated queue. At eight workers, the default 64 batches give eight batches per worker. Check measured compute duration against the existing two-second idle poll and database overhead before choosing Day 6 inputs. Keep benchmark-only dependencies out of the runtime image.

## Done

Added worker thread controls, a standard-library benchmark command and tests for warm-up exclusion, input defaults, replica checks, failed campaigns, deadlines and photon accounting. The two raw artifacts were parsed after the live runs. See [benchmark commands and conditions](../benchmarks.md).
## Commits

- `b01f7b5` — Day 5 plan.

- `44a14a2` — Worker thread limits verified inside the container. All 174 existing tests passed.
- `d96d94c` — Harness and tests. Nine focused and 183 full-suite tests passed, with the two existing dependency warnings.
- `45206e4` — Benchmark guide, smoke and calibration evidence.

- `8bb3f80` — Benchmark walkthrough and timing definitions.
- Tag `day-05` identifies the closing commit.

## Explanation

### Big picture

Imagine giving one lab assistant a tray of samples, then giving two assistants an identical tray to share. To learn what the second assistant contributes, keep the number of samples, the procedure and the finish line fixed. ComputeGrid does this with a seeded campaign. The finish line is when the submitting client sees a completed result. This is strong scaling, a useful question for scientific grid workloads with a fixed amount of work.

### What happens during a measurement

1. The runner starts an isolated Compose project with its own queue and database. Once the requested worker containers have started and both API health checks respond, it runs one warm-up campaign. This exercises the execution path before the measured repeats. The warm-up counts are kept for replay checks and its timing is stored separately.
2. For each repeat, a monotonic client clock starts just before the POST and stops at the first GET showing completion. The default client poll interval is 0.2 seconds. After timing, the runner retrieves each job's creation, start and completion timestamps and its simulation runtime. These clocks answer different questions.
3. Every completed campaign must account for all submitted photons and match the first warm-up's counts. A failed campaign, deadline or changed worker population invalidates the run. The raw JSON keeps the arguments, CPU and RAM information, Docker limits, warm-ups and samples together.

### Worked example

The smoke workload split 10,000 photons into eight jobs of 1,250. Both worker configurations returned 3,736 transmitted and 6,264 absorbed. One measured sample per configuration verified the procedure. Day 6 will use repeated timings to estimate speedup.

In the third calibration repeat, the single 50-million-photon job spent **0.377 seconds** inside the simulation. The client observed campaign completion after **1.794 seconds**. The remaining **1.418 seconds** (using the unrounded measurements) includes submission, queue wait, database work and observing completion. Those two numbers alone cannot apportion the gap. An idle worker sleeps for two seconds after finding an empty queue. A worker draining a backlog can immediately take the next job. This is why the planned full experiment uses 64 batches.

### Code walkthrough

- In `docker-compose.yml`, worker settings cap OpenMP, OpenBLAS and MKL at one thread each. This controls nested library parallelism during comparisons. The random sampling kernel need not use all three libraries.
- In `benchmarks/run_scaling.py`, `main` manages the isolated stack and JSON artifact. `hardware` records host resources and Docker limits. `wait_ready` checks the API and worker startup. `measure_group` separates warm-ups from measured repeats and checks worker IDs. `run_campaign` handles submission, polling, validation and post-timing job detail retrieval.
- `tests/test_scaling_benchmark.py` exercises missed deadlines, failed campaigns, incorrect counts, replica mismatches and warm-up exclusion. The live Compose smoke test covers the real service boundaries. The full local build suite passed all 183 tests.
- `docs/benchmarks.md` gives the commands and timing definitions. The two files under `benchmarks/results/` preserve the observations, and `PROGRESS.md` records the Phase 3 milestone.

### How to verify it yourself

From the repository, inspect the saved measurements or run the smoke command with Docker Desktop running.

```powershell
$cal = Get-Content -Raw benchmarks/results/scaling-20261224T162316578604Z.json | ConvertFrom-Json
$cal.samples | Select-Object elapsed_seconds, @{Name='WorkerComputeSeconds';Expression={$_.jobs[0].runtime_seconds}}
python benchmarks/run_scaling.py --label smoke --workers 1 2 --batches 8 --total-photons 10000 --repeats 1
```

### Interview questions

- **How will you calculate speedup and efficiency?** Divide the one-worker median client time by the N-worker median for the same workload. Divide that speedup by N for efficiency. Ideal linear scaling gives efficiency 1.
- **Why record hardware?** The host has eight physical cores and twelve logical cores. Workers, the API, Redis and PostgreSQL share those resources. A Docker CPU allowance of twelve does not imply twelve dedicated physical cores.
- **Why might doubling workers yield less than double the speed?** Submission, observation and other serial work still take time. This serial fraction limits speedup, as described by Amdahl's law. Queue polling and competition for shared resources can add further delays.
- **What limitation did calibration reveal?** Even the largest legal batch used less than half a second of compute in all three samples on this machine. The end-to-end result is sensitive to worker wake-up, client polling and database activity.

### Check your understanding

1. If the worker reports 0.377 seconds and the client reports 1.794 seconds for the same one-batch campaign, which value belongs in the end-to-end speedup calculation, and why?
2. At eight workers, why keep the total photon count and batch count identical to the one-worker run?
## Measured results

The closing run migrated a fresh PostgreSQL database to `0002_campaigns`. Alembic found no schema drift and all 183 tests passed in 5.11 seconds with the two existing dependency deprecation warnings. Reading back the committed JSON confirmed the recorded counts and the calibration median.

The [smoke run](../../benchmarks/results/scaling-20261224T162212878564Z.json) produced two excluded warm-ups and two measured samples across one and two workers. All four campaigns accounted for 10,000 photons with identical counts. The [calibration](../../benchmarks/results/scaling-20261224T162316578604Z.json) produced one excluded warm-up and three measured samples at 50 million photons per batch. Median worker compute time was 0.377 seconds. Both artifacts contain the Windows host inventory, Docker limits, workload, client timings and server job timestamps.
## Problems & decisions

The maximum legal batch stayed below one second on this machine. Day 6 will use 64 maximum-size batches and report end-to-end campaign scaling, including queue polling and shared service costs. No benchmark-specific Python dependency was required.
## Carry-over
Day 5 acceptance criteria are complete. Day 6 will collect three measured repeats at each of 1, 2, 4 and 8 workers, compare median client elapsed times and plot speedup and efficiency.

## Ideas for later
None recorded.

## Glossary

- **Strong scaling** measures completion time for fixed total work as worker count varies.
- **Warm-up** is a preliminary run excluded from the measured sample set.
- **Median** is the middle value of sorted repeat measurements.
- **Speedup** is baseline time divided by parallel time.
- **Efficiency** is speedup divided by worker count.
