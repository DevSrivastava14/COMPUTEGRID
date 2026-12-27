# Enhancement Progress

**Current day:** 9 | **Current phase:** 6 | **Baseline tests:** 117 (playbook) | **Latest local test run:** 214 passed, 2 warnings (Day 9 close)

Earlier platform work is recorded in [COMPUTEGRID_PROGRESS.md](COMPUTEGRID_PROGRESS.md).

## Day log
| Day | Phase slice | Status | Date | Commits | Notes |
|-----|-------------|--------|------|---------|-------|
| [01](docs/devlog/day-01.md) | 1 · Monte Carlo core and unit tests | Closed | 2026-12-22 | c2a5eb9, aab9ffd, tag `day-01` | Core and tests complete |
| [02](docs/devlog/day-02.md) | 1 · Monte Carlo workload integration | Closed | 2026-12-22 | ac0b05e through 44e1210, tag `day-02` | Verified in Compose, job 48 |
| [03](docs/devlog/day-03.md) | 2 · Alembic baseline and campaign schema | Closed | 2026-12-23 | 37015d0 through tag `day-03` | Migrations verified locally, in Compose and CI |
| [04](docs/devlog/day-04.md) | 2 · Campaign submission, seeding and aggregation | Closed | 2026-12-23 | 293169c through tag `day-04` | Phase 2 complete |
| [05](docs/devlog/day-05.md) | 3 · Worker-scaling benchmark harness | Closed | 2026-12-24 | b01f7b5 through tag `day-05` | Smoke and calibration verified |
| [06](docs/devlog/day-06.md) | 3 · Worker-scaling experiment and analysis | Closed | 2026-12-25 | da544d0 through tag `day-06` | Phase 3 complete |
| [07](docs/devlog/day-07.md) | 4 · Blocking dequeue with BLPOP and latency benchmark | Closed | 2026-12-26 | feb5823 through tag `day-07` | Phase 4 complete |
| [08](docs/devlog/day-08.md) | 5 · Web UI workload card and thickness-scan SVG plot | Closed | 2026-12-27 | 700c30e through tag `day-08` | Phase 5 complete |
| [09](docs/devlog/day-09.md) | 6 · Validation plots, README refresh & CV claims | Closed | 2026-12-27 | 357607d through tag `day-09` | Phase 6 complete |

## Phase checklists
### Phase 1: Monte Carlo workload
- [x] Implement all specified result fields with bounded memory and JSON-safe values.
- [x] Verify reproducibility, edge cases and fixed-seed absolute z-scores below 4.
- [x] Reject invalid submissions with 422 and complete valid jobs through the worker.
- [x] Pass the 117 baseline tests and new tests with unchanged, [green CI](https://github.com/DevSrivastava14/COMPUTEGRID/actions/runs/51116084563).
- [x] Update the README workload table.

### Phase 2: Campaigns
- [x] Verify Alembic baseline and campaign migrations on a fresh database and in Docker, including downgrade.
- [x] Implement campaign endpoints with exact photon accounting.
- [x] Test reproducibility across execution orders.
- [x] Pass all tests and document the API in the README.

### Phase 3: Scaling
- [x] Reproduce the benchmark with one command and record raw results and hardware.
- [x] Generate speedup and efficiency plots from committed data.
- [x] Document methods, measured results and limits in `docs/benchmarks.md`.

### Phase 4: Blocking dequeue
- [x] Collect comparable latency measurements with identical scripts and parameters.
- [x] Use BLPOP, preserve shutdown behavior and pass updated tests.
- [x] Document the comparison and the risk of a crash between pop and claim.

### Phase 5: UI (optional)
- [x] Run the workload end to end from the UI.
- [x] Plot a thickness scan with error bars and the analytic curve.

### Phase 6: Validation
- [x] Generate both validation plots from committed data and report the measured slope and z-statistics.
- [x] Update README and verify its test count against a real run.
- [x] Support each statement in `docs/cv-claims.md` with evidence.

### Phase 7: C++ core (optional — Skipped)
- *Skipped:* Concluded enhancement after completing Phases 1–6 (all core phases plus optional UI) with 214 passing tests, validation plots, benchmarks, and CV claims ledger.

## Measured numbers ledger
| Date | What | Value | Hardware / conditions | Evidence file |
|------|------|-------|-----------------------|---------------|
| 2026-12-27 | `1/√N` error-scaling log-log slope | `-0.5024` (theoretical `-0.5000`) | `N = 10^3` to `10^6`, `R = 200` seeds/N, `μ = 0.5`, `x = 2.0`, `root_seed = 202609` | [Error scaling JSON](validation/results/error-scaling.json) / [Plot](docs/validation/error-scaling.png) |
| 2026-12-27 | `z`-score normality distribution | `mean = +0.0031`, `std = 1.0083`, `68.3%` within `±1σ`, `max |z| = 3.28` | `N = 10^5`, `R = 1,000` seeds, `μ = 0.5`, `x = 2.0`, `root_seed = 202610` | [z-score JSON](validation/results/zscore-distribution.json) / [Plot](docs/validation/zscore-distribution.png) |
| 2026-12-27 | Day 9 closing suite | 214 passed, 2 warnings (4.48 s) | Fresh local PostgreSQL database (`computegrid_test`) at migration head | [Day 9 results](docs/devlog/day-09.md#measured-results) |
| 2026-12-27 | Day 8 closing suite | 209 passed, 2 warnings (6.24 s) | Fresh local PostgreSQL database (`computegrid_test`) at migration head | [Day 8 results](docs/devlog/day-08.md#measured-results) |
| 2026-12-26 | Queue-wait latency P50 / P95 / P99: 2 s polling vs. BLPOP (5 s timeout) | 1,049.74 / 1,936.91 / 1,979.56 ms → 11.08 / 16.45 / 21.54 ms | i5-13420H, 8 physical / 12 logical cores, Windows 11, 16,857,817,088 bytes RAM, Docker 12 CPUs / 8,166,977,536 bytes; 1 worker, 200 tiny MC jobs spaced 0.5 s apart, 3 warm-ups | [Baseline](benchmarks/results/latency-baseline-20261226T144319381027Z.json) / [After](benchmarks/results/latency-after-20261226T175610854638Z.json) |
| 2026-12-26 | Day 7 closing suite | 207 passed, 2 warnings (3.58 s) | Fresh local PostgreSQL database (`computegrid_test`) at migration head | [Day 7 results](docs/devlog/day-07.md#measured-results) |
| 2026-12-24 | Median client time for 1 / 2 / 4 / 8 workers | 24.90 / 10.71 / 5.95 / 6.46 s | i5-13420H, 8 physical / 12 logical cores, Windows 11, 16,857,817,088 bytes RAM, Docker 12 CPUs / 8,166,973,440 bytes; 3.2 billion photons, 64 batches, three repeats per configuration | [Full run](benchmarks/results/scaling-20261224T173049628142Z.json) |
| 2026-12-22 | Closing test suite | 135 passed, 2 warnings | Local Windows environment with PostgreSQL | [Day 1 results](docs/devlog/day-01.md#measured-results) |
| 2026-12-22 | Photon transmission | 377 of 1,000 | Seed 42, thickness 2 cm, mu 0.5 per cm | [Day 1 example](docs/devlog/day-01.md#concepts) |
| 2026-12-22 | Day 2 closing suite | 147 passed, 2 warnings | Local Windows environment with PostgreSQL | [Day 2 results](docs/devlog/day-02.md#measured-results) |
| 2026-12-23 | Day 3 closing suite | 149 passed, 2 warnings | Fresh local PostgreSQL database at migration head | [Day 3 devlog](docs/devlog/day-03.md) |
| 2026-12-23 | Day 4 closing suite | 174 passed, 2 warnings | Fresh local PostgreSQL database at migration head | [Day 4 results](docs/devlog/day-04.md#measured-results) |
| 2026-12-24 | Day 5 closing suite | 183 passed, 2 warnings | Fresh local PostgreSQL database at migration head | [Day 5 results](docs/devlog/day-05.md#measured-results) |
| 2026-12-25 | Day 6 closing suite | 191 passed, 2 warnings | Fresh local PostgreSQL database at migration head | [Day 6 results](docs/devlog/day-06.md#measured-results) |
| 2026-12-24 | Median worker compute time per 50-million-photon batch | 0.377 s | i5-13420H, 8 physical / 12 logical cores, Windows 11, 16,857,817,088 bytes RAM, Docker 12 CPUs / 8,166,977,536 bytes, one worker, three measured repeats | [Calibration JSON](benchmarks/results/scaling-20261224T162316578604Z.json) |

## Verified claims ledger
| Claim | Evidence (file / commit / plot) | Verified on |
|-------|----------------------------------|-------------|
| Monte Carlo transmission uncertainty follows `1/√N` with OLS log-log slope `-0.5024` across `N = 10^3–10^6` (`R = 200` seeds each), and 1,000 independent `N = 10^5` runs yield `N(0, 1)` `z`-scores (`mean = +0.0031`, `std = 1.0083`, `68.3%` within `±1σ`, `0` beyond `4σ`). | [Error scaling](docs/validation/error-scaling.png), [z-score plot](docs/validation/zscore-distribution.png), [CV claims](docs/cv-claims.md), `357607d` | 2026-12-27 |
| Replacing the worker's 2 s polling sleep with Redis `BLPOP` (`timeout=5 s`, `socket_timeout=10 s`) reduced median server queue wait from 1,049.74 ms to 11.08 ms (~94.7×) and P99 queue wait from 1,979.56 ms to 21.54 ms (~91.9×) across 200 steady-rate jobs. | [Benchmark report](docs/benchmarks.md), `4560b89` | 2026-12-26 |
| Four workers had the lowest observed median time for this fixed 3.2-billion-photon campaign on the benchmark host, at 5.95 seconds and 4.18× the one-worker speed. | [Report and raw data](docs/benchmarks.md) | 2026-12-25 |
| One- and two-worker smoke configurations reproduced the same counts for 10,000 photons across eight batches. | [Smoke JSON](benchmarks/results/scaling-20261224T162212878564Z.json) | 2026-12-24 |
| Opposite batch execution orders produced identical aggregates in the worker integration test. A two-worker Compose campaign accounted for all 1,003 photons across four batches. | [Integration tests](tests/test_campaign_api.py) and [live result](docs/devlog/day-04.md#measured-results) | 2026-12-23 |
| All original fields of 344 copied jobs survived campaign schema upgrade, downgrade and re-upgrade. | [Day 3 migration rehearsal](docs/devlog/day-03.md#measured-results) | 2026-12-22 |
| An HTTP submission completed through Redis and a Compose worker. Job 48 returned the seeded result of 377 transmitted and 623 absorbed. | [Recorded POST and GET responses](docs/devlog/day-02.md#measured-results) | 2026-12-22 |
| Replaying a generated seed reproduces the scientific results. Transmission agrees with Beer-Lambert within four theoretical standard errors for three fixed test seeds. | [Workload tests](tests/test_monte_carlo.py), c2a5eb9 | 2026-12-22 |

## Carry-over
- Existing pre-Alembic databases require one-time baseline verification and adoption before running the updated application.

## Ideas for later
- Add a `queued`-job reconciliation sweep (or `BLMOVE` / Redis Streams consumer groups) to close the pop-before-claim crash window.
- Add a log-Y scale toggle on the thickness-scan SVG chart so exponential decay `exp(-μx)` plots as a straight line with slope `-μ`.
