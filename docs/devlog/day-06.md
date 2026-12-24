# Day 06 — Measure worker scaling (2026-12-24)

**Phase:** 3 | **Branch:** `main` | **Status:** Planned

## Plan

Measure how much sooner a client receives a completed campaign as worker count increases, and identify which configuration has the lowest observed median time on this host.

### Layers and planned commits

| Layer | Expected files | Work and commit preview |
|---|---|---|
| Experiment | `benchmarks/results/scaling-<timestamp>.json` | Run `python benchmarks/run_scaling.py` on an otherwise quiet host, inspect the saved hardware and samples, and commit the verified raw data. `bench(scaling): record full worker scaling experiment` |
| Analysis | `benchmarks/plot_scaling.py`, `requirements-dev.txt`, `tests/test_plot_scaling.py`, `docs/validation/scaling-speedup.png`, `docs/validation/scaling-efficiency.png` | Accept the raw file as an explicit input, derive the table and both plots from the same summary, and keep Matplotlib a development dependency. Test median selection, one-worker normalization and rejection of incomplete evidence. `bench(scaling): plot measured speedup and efficiency` |
| Documentation | `docs/benchmarks.md`, `PROGRESS.md`, `docs/devlog/day-06.md` | Publish the reproduction commands, hardware and Docker limits, timing table, plots, observed variation and limitations. Link the measured ledger entries to the raw JSON. `docs(benchmarks): explain measured worker scaling` |

### Acceptance criteria

- [ ] Hold the workload at 3.2 billion photons, 64 batches of 50 million, root seed 42, thickness 2 cm and mu 0.5 per cm. Keep the worker thread limits at one and client polling at 0.2 seconds.
- [ ] Verify a complete scaling artifact containing four warm-ups and twelve measured campaigns: three repeats each at 1, 2, 4 and 8 workers. Check successful completion, 64 jobs per campaign and identical scientific counts across all configurations.
- [ ] For each worker count N, report the median client elapsed time and the range of its three measured samples. Compute speedup as T1/TN and efficiency as 100 × T1/(N × TN). Confirm the one-worker row is 1× and 100%.
- [ ] Regenerate both labelled PNGs from the committed JSON. Include the ideal linear speedup and 100% efficiency references. Report the observed outcome even if additional workers slow the campaign down.
- [ ] Verify the results against the raw samples, run focused checks and the full suite from the 183-test baseline, then push directly to main and check CI.

### Concepts

- Strong scaling compares the same scientific workload at different worker counts.
- Median end-to-end time includes submission, queueing, execution, persistence and client observation.
- Efficiency measures how much speedup each additional worker contributes on average relative to the one-worker baseline.
- Three repeats show the observed spread. A small difference between medians warrants caution when the sample ranges overlap.

### Risks and first checks

Use the full run's hardware and Docker inventory. Day 5 measured 0.377 seconds of median compute for one maximum-size batch, while an idle worker can sleep for two seconds. Compare server job timestamps and client elapsed times within their respective clocks. Treat polling, shared CPU and database contention as possible explanations unless the evidence isolates an effect. Record competing host activity if observed; keep the user's applications running.

## Done
## Commits
## Explanation
## Measured results
## Problems & decisions
## Carry-over
## Ideas for later
