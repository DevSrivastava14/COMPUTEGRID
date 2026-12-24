# Worker scaling benchmark

### Full experiment — 24 December 2026

Four workers had the lowest observed median end-to-end time: **5.95 seconds** for 3.2 billion photons across 64 jobs, compared with **24.90 seconds** for one worker. All four warm-ups and twelve measured campaigns returned 1,177,211,947 transmitted and 2,022,788,053 absorbed. Each configuration used the same root seed (42), material parameters and batch split. [Raw campaign and job measurements](../benchmarks/results/scaling-20261224T173049628142Z.json)

| Workers | Median (s) | Range (s) | Speedup | Efficiency |
|---:|---:|---:|---:|---:|
| 1 | 24.90 | 23.88–25.02 | 1.00× | 100.0% |
| 2 | 10.71 | 10.22–11.89 | 2.33× | 116.3% |
| 4 | 5.95 | 5.55–7.27 | 4.18× | 104.6% |
| 8 | 6.46 | 6.00–6.68 | 3.85× | 48.2% |

![Measured speedup and ideal linear reference across 1, 2, 4 and 8 workers](validation/scaling-speedup.png)

![Measured efficiency relative to the one-worker baseline and 100 percent reference](validation/scaling-efficiency.png)

**Interpretation.** Efficiencies above 100% at two and four workers are ratios of measured client medians. The one-worker baseline includes fixed overhead and run-to-run variation. Individual jobs also ran at different speeds: across the 192 measured job records per configuration, the median compute times were 0.341, 0.280, 0.310 and 0.687 seconds per batch for 1, 2, 4 and 8 workers respectively. Extra concurrency at eight coincided with slower per-job computation. Its median campaign time was about 9% longer than at four, though the three-run ranges overlap.

**Conditions and limits.** Windows 11, Intel Core i5-13420H, eight physical and twelve logical cores, 16,857,817,088 bytes of host RAM. Docker reported twelve CPUs and 8,166,973,440 bytes of memory during this experiment. Workers, API, Redis and PostgreSQL shared the machine. Idle workers can sleep for two seconds, and the client polls at 0.2-second intervals. CPU scheduling, memory bandwidth, polling and database contention are plausible contributors. The experiment collected no utilization, thermal or lock traces to distinguish them. Each group ran once in ascending worker-count order with three measured repeats, so background activity and run order may affect the comparison.

**Reproduce.** Run the harness for new data, or regenerate the published table and both figures from the committed JSON:

```powershell
python benchmarks/run_scaling.py
python -m pip install -r requirements-dev.txt
python benchmarks/plot_scaling.py benchmarks/results/scaling-20261224T173049628142Z.json
```

Run these commands from the repository with Python 3.13 and Docker Compose v2 available. The runner uses the Python standard library. Docker Desktop must be running on Windows or macOS. Host inventory uses PowerShell CIM on Windows, sysctl on macOS and lscpu on Linux. The live checks below were run on Windows.

### Reproduce the Day 5 checks

```powershell
python benchmarks/run_scaling.py --label smoke --workers 1 2 --batches 8 --total-photons 10000 --repeats 1
python benchmarks/run_scaling.py --label calibration --workers 1 --batches 1 --total-photons 50000000 --repeats 3
```

Each invocation builds an isolated Compose project, binds its API to a random loopback port, and removes the project and its test volume after recording the JSON. Results live under `benchmarks/results/`. The runner verifies worker startup logs and API readiness, checks the replica count, and checks completed photon counts against the first warm-up. Errors end the experiment and mark the artifact incomplete. Warm-ups have their own array and are excluded from measured samples.

### Timing and experiment design

The client starts a monotonic clock immediately before POST and stops it when a GET first reports completion. This includes HTTP, database, queue and worker costs and the delay until the client observes completion. The default poll interval is 0.2 seconds. Per-job creation, start and completion timestamps and compute runtimes are retrieved afterward. Compare server timestamps with one another. Use the client elapsed time for end-to-end comparisons.

The full run used the defaults: 1, 2, 4 and 8 workers, 64 batches, 3.2 billion photons, root seed 42, thickness 2 cm and mu 0.5 per cm. The runner discards one warm-up per configuration and records three repeats. Speedup is the one-worker median divided by the N-worker median. Efficiency is speedup divided by N, expressed as a percentage in the table.

### Smoke and calibration observations

- Both smoke configurations reproduced 3,736 transmitted and 6,264 absorbed across eight batches of 1,250 photons. One measured sample per configuration verifies the procedure. [Smoke JSON](../benchmarks/results/scaling-20261224T162212878564Z.json)
- The maximum supported batch of 50 million photons took 0.456, 0.350 and 0.377 seconds of worker compute time in three measured runs. The median was 0.377 seconds, well below the two-second sleep after an empty queue poll. Day 6 uses the maximum batch size and enough batches to sustain a backlog. Report the resulting speedup as end-to-end platform scaling. [Calibration JSON](../benchmarks/results/scaling-20261224T162316578604Z.json)
- The host was a Windows 11 Intel Core i5-13420H with eight physical cores, twelve logical cores and 16,857,817,088 bytes of RAM. The Docker engine reported twelve CPUs and 8,166,977,536 bytes of memory. API, PostgreSQL, Redis and workers share these resources. Worker OMP, OpenBLAS and MKL thread limits were each one.
