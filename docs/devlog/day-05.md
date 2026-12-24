# Day 05 — Build the worker-scaling benchmark (2026-12-24)

**Phase:** 3 | **Branch:** `main` | **Status:** In progress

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

- `44a14a2` — Worker thread limits verified inside the container. All 174 existing tests passed.
- `d96d94c` — Harness and tests. Nine focused and 183 full-suite tests passed, with the two existing dependency warnings.
## Explanation
## Measured results

The [smoke run](../../benchmarks/results/scaling-20261224T162212878564Z.json) produced two excluded warm-ups and two measured samples across one and two workers. All four campaigns accounted for 10,000 photons with identical counts. The [calibration](../../benchmarks/results/scaling-20261224T162316578604Z.json) produced one excluded warm-up and three measured samples at 50 million photons per batch. Median worker compute time was 0.377 seconds. Both artifacts contain the Windows host inventory, Docker limits, workload, client timings and server job timestamps.
## Problems & decisions

The maximum legal batch stayed below one second on this machine. Day 6 will use 64 maximum-size batches and report end-to-end campaign scaling, including queue polling and shared service costs. No benchmark-specific Python dependency was required.
## Carry-over
## Ideas for later
