# Worker scaling benchmark

Run these commands from the repository with Python 3.13 and Docker Compose v2 available. The runner uses the Python standard library. Docker Desktop must be running on Windows or macOS. Host inventory uses PowerShell CIM on Windows, sysctl on macOS and lscpu on Linux. The live checks below were run on Windows.

### Reproduce the Day 5 checks

```powershell
python benchmarks/run_scaling.py --label smoke --workers 1 2 --batches 8 --total-photons 10000 --repeats 1
python benchmarks/run_scaling.py --label calibration --workers 1 --batches 1 --total-photons 50000000 --repeats 3
```

Each invocation builds an isolated Compose project, binds its API to a random loopback port, and removes the project and its test volume after recording the JSON. Results live under `benchmarks/results/`. The runner verifies worker startup logs and API readiness, checks the replica count, and checks completed photon counts against the first warm-up. Errors end the experiment and mark the artifact incomplete. Warm-ups have their own array and are excluded from measured samples.

### Timing and experiment design

The client starts a monotonic clock immediately before POST and stops it when a GET first reports completion. This includes HTTP, database, queue and worker costs and the delay until the client observes completion. The default poll interval is 0.2 seconds. Per-job creation, start and completion timestamps and compute runtimes are retrieved afterward. Compare server timestamps with one another. Use the client elapsed time for end-to-end comparisons.

The planned full command is `python benchmarks/run_scaling.py`. Defaults are 1, 2, 4 and 8 workers, 64 batches, 3.2 billion photons, root seed 42, thickness 2 cm and mu 0.5 per cm. The runner discards one warm-up per configuration and records three repeats. For Day 6 compare median elapsed times for the same workload. Speedup is the one-worker median divided by the N-worker median. Efficiency is speedup divided by N.

### Smoke and calibration observations

- Both smoke configurations reproduced 3,736 transmitted and 6,264 absorbed across eight batches of 1,250 photons. One measured sample per configuration verifies the procedure. [Smoke JSON](../benchmarks/results/scaling-20261224T162212878564Z.json)
- The maximum supported batch of 50 million photons took 0.456, 0.350 and 0.377 seconds of worker compute time in three measured runs. The median was 0.377 seconds, well below the two-second sleep after an empty queue poll. Day 6 uses the maximum batch size and enough batches to sustain a backlog. Report the resulting speedup as end-to-end platform scaling. [Calibration JSON](../benchmarks/results/scaling-20261224T162316578604Z.json)
- The host was a Windows 11 Intel Core i5-13420H with eight physical cores, twelve logical cores and 16,857,817,088 bytes of RAM. The Docker engine reported twelve CPUs and 8,166,977,536 bytes of memory. API, PostgreSQL, Redis and workers share these resources. Worker OMP, OpenBLAS and MKL thread limits were each one.
