# Day 06 — Measure worker scaling (2026-12-24)

**Phase:** 3 | **Branch:** `main` | **Status:** Closed on 2026-12-25

## Plan

Measure how much sooner a client receives a completed campaign as worker count increases, and identify which configuration has the lowest observed median time on this host.

### Layers and planned commits

| Layer | Expected files | Work and commit preview |
|---|---|---|
| Experiment | `benchmarks/results/scaling-<timestamp>.json` | Run `python benchmarks/run_scaling.py` on an otherwise quiet host, inspect the saved hardware and samples, and commit the verified raw data. `bench(scaling): record full worker scaling experiment` |
| Analysis | `benchmarks/plot_scaling.py`, `requirements-dev.txt`, `tests/test_plot_scaling.py`, `docs/validation/scaling-speedup.png`, `docs/validation/scaling-efficiency.png` | Accept the raw file as an explicit input, derive the table and both plots from the same summary, and keep Matplotlib a development dependency. Test median selection, one-worker normalization and rejection of incomplete evidence. `bench(scaling): plot measured speedup and efficiency` |
| Documentation | `docs/benchmarks.md`, `PROGRESS.md`, `docs/devlog/day-06.md` | Publish the reproduction commands, hardware and Docker limits, timing table, plots, observed variation and limitations. Link the measured ledger entries to the raw JSON. `docs(benchmarks): explain measured worker scaling` |

### Acceptance criteria

- [x] Hold the workload at 3.2 billion photons, 64 batches of 50 million, root seed 42, thickness 2 cm and mu 0.5 per cm. Keep the worker thread limits at one and client polling at 0.2 seconds.
- [x] Verify a complete scaling artifact containing four warm-ups and twelve measured campaigns: three repeats each at 1, 2, 4 and 8 workers. Check successful completion, 64 jobs per campaign and identical scientific counts across all configurations.
- [x] For each worker count N, report the median client elapsed time and the range of its three measured samples. Compute speedup as T1/TN and efficiency as 100 × T1/(N × TN). Confirm the one-worker row is 1× and 100%.
- [x] Regenerate both labelled PNGs from the committed JSON. Include the ideal linear speedup and 100% efficiency references. Report the observed outcome even if additional workers slow the campaign down.
- [x] Verify the results against the raw samples, run focused checks and the full suite from the 183-test baseline, then push directly to main and check CI.

### Concepts

- Strong scaling compares the same scientific workload at different worker counts.
- Median end-to-end time includes submission, queueing, execution, persistence and client observation.
- Efficiency measures how much speedup each additional worker contributes on average relative to the one-worker baseline.
- Three repeats show the observed spread. A small difference between medians warrants caution when the sample ranges overlap.

### Risks and first checks

Use the full run's hardware and Docker inventory. Day 5 measured 0.377 seconds of median compute for one maximum-size batch, while an idle worker can sleep for two seconds. Compare server job timestamps and client elapsed times within their respective clocks. Treat polling, shared CPU and database contention as possible explanations unless the evidence isolates an effect. Record competing host activity if observed; keep the user's applications running.

## Done

Ran the full Compose experiment, validated the scientific counts and generated both figures with the same summary function used for the table. [Results and interpretation](../benchmarks.md)

## Commits

- `da544d0` — Day 6 experiment plan.

- `7a3f2fd` — Full raw experiment. Nine existing harness tests and all 183 existing tests passed.
- `a1609b0` — Analysis, figures and development-only plotting dependency. Eight focused and all 191 tests passed.
- `65a32e3` — Published the measurements, interpretation and progress ledger.

- `1b54d80` — Day 6 walkthrough and interpretation.
- Tag `day-06` identifies the closing commit.

## Explanation


### Big picture

Imagine timing a lab processing 64 trays. You start when the trays arrive and stop when the final result reaches you. Adding lab assistants only helps if the whole order finishes sooner. ComputeGrid measured that same user-visible outcome for a detector-inspired simulation with 64 equal jobs. This gives an interview claim grounded in a specific workload and machine.

### How the comparison worked

The experiment used 1, 2, 4 and 8 worker processes. Each campaign contained 64 batches of 50 million photons with the same root seed and material. Holding the work fixed while changing the worker count is strong scaling. Each group ran one warm-up followed by three measured campaigns. All 16 campaigns produced identical counts. Client elapsed time includes submission, queueing, calculation, database writes and the wait for the next status poll.

### From three timings to one point on the plot

Four workers took 5.55, 5.95 and 7.27 seconds in sorted order. The middle observation, 5.95 seconds, is the median. Divide the one-worker median by the four-worker median to get speedup: 24.90 / 5.95 is about 4.18. Divide the unrounded speedup by four and multiply by 100 to get 104.6% efficiency. The plot uses unrounded inputs. Its dashed line shows what would happen if doubling the worker count always halved completion time.

The efficiency percentage compares elapsed times. CPU utilization would require a separate measurement. Because different configurations were timed in separate runs, the rate at which an individual job ran could change too. At two workers the median compute time per batch was 0.280 s versus 0.341 s at one. This helps interpret the observed above-linear speedup; it does not establish its cause.

### Why the curve bends at eight

The median batch took 0.310 seconds to compute at four workers and 0.687 seconds at eight. More jobs could run concurrently, but individual jobs took longer. Campaign time rose from 5.95 to 6.46 seconds. The Windows host had eight physical cores shared by the workers, API, PostgreSQL and Redis. Shared resources and queue timing are plausible contributors. Three repeats per configuration, in ascending worker-count order, leave uncertainty: the slowest four-worker run took 7.27 seconds, longer than every eight-worker run. Four was the fastest observed median on this host.

### Code walkthrough

- The existing `benchmarks/run_scaling.py` produced the timestamped JSON in `benchmarks/results/`. It records warm-ups separately, making it possible to audit which samples entered the calculations.
- In `benchmarks/plot_scaling.py`, `summarize` validates the artifact, requires a one-worker baseline and checks counts, completed job records, repeat indices and positive elapsed times. It turns each group into a `ScalingRow`. Both `markdown_table` and `render` consume those same rows, so the table and the two PNGs under `docs/validation/` share one calculation.
- `tests/test_plot_scaling.py` checks the math using known values and exercises missing, duplicate and inconsistent evidence. `requirements-dev.txt` supplies Matplotlib for regenerating figures. `docs/benchmarks.md` records the hardware, method, results and limits. `PROGRESS.md` links the ledger to the raw file.

### Verify it yourself

From the repository with the project Python environment active, run:

```powershell
python -m pip install -r requirements-dev.txt
python benchmarks/plot_scaling.py benchmarks/results/scaling-20261224T173049628142Z.json
python -m pytest -q tests/test_plot_scaling.py
```

The second command reads the saved experiment, prints the table and regenerates both plots.

### Interview questions

- **How did you keep the comparison fair?** Every worker count processed the same 64 batches with the same photon total, parameters and seed. Every campaign reproduced the same scientific counts.
- **How much faster did it get?** Four workers reduced the median time from 24.90 to 5.95 seconds for 3.2 billion photons on this host.
- **Why use client time?** A client needs a completed campaign. Timing one job's compute function leaves out queueing, persistence, polling and the remaining jobs.
- **What limits the conclusion?** Three repeats show variation, and the four- and eight-worker ranges overlap. The timings reveal slower batches at eight workers. Identifying the underlying resource bottleneck would need further measurements.

### Check your understanding

1. Four workers reported 104.6% efficiency. What two quantities are being compared, and why can the result exceed 100%?
2. If one four-worker run took 7.27 seconds and the eight-worker median was 6.46 seconds, what can you accurately claim about which configuration was fastest?
## Measured results

On 2026-12-25, the closing check reproduced the published table and both plots from the committed JSON. Both regenerated images matched the saved pixels. A fresh PostgreSQL database reached `0002_campaigns` with no schema drift. All 191 tests passed in 3.02 seconds with the two existing dependency deprecation warnings.

The [raw data](../../benchmarks/results/scaling-20261224T173049628142Z.json) contain four warm-ups and twelve measured campaigns. All sixteen returned 1,177,211,947 transmitted and 2,022,788,053 absorbed. Four workers had the lowest observed median, 5.95 seconds (4.18× speedup). At eight workers the median was 6.46 seconds (3.85×). The ranges overlap. All hardware, sample ranges and efficiency values are recorded in the benchmark report.
## Problems & decisions

The two- and four-worker efficiency estimates exceed 100% relative to the measured one-worker baseline. Per-batch compute times varied across configurations. The runner collected end-to-end timings and job timestamps; attributing differences to particular hardware or database resources requires separate instrumentation.
## Carry-over
All Phase 3 acceptance criteria are complete. Day 7 starts with a queue-wait latency baseline on the existing polling worker.

## Ideas for later
None recorded.

## Glossary

- **Median** — the middle value of the sorted measured repeats.
- **Speedup** — one-worker median time divided by the median time for the chosen worker count.
- **Parallel efficiency** — speedup divided by worker count, expressed as a percentage.
- **Observed range** — the smallest and largest measured times in a configuration.
