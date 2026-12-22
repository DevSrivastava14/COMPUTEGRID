# Day 01: Seeded photon attenuation (2026-12-22)
**Phase:** 1 (core and unit tests) | **Branch:** `feat/phase-1-mc-workload` | **Status:** In progress

## Plan
### Goal
Estimate the fraction of photons that cross a purely absorbing slab and check the reproducible simulation against the Beer-Lambert prediction.

### Tasks by layer
1. **Preflight** — Check Git state, switch to the phase branch when clear, inspect `tests/conftest.py` for PostgreSQL requirements and run the baseline suite.
2. **Core logic** — Add `monte_carlo_attenuation(input_data)` in `app/compute.py`. Validate inputs, generate and return a seed when omitted, and use a local NumPy generator. Sample exponential interaction distances in chunks of at most one million photons. Count distances greater than the slab thickness and calculate the statistics below.
3. **Core tests** — Add `tests/test_monte_carlo.py` with fixed examples, edge cases, a multi-chunk run, generated-seed replay and strict JSON checks. Run focused tests and the full suite before committing.
4. **Tracking** — Record verified progress in `PROGRESS.md` and the commit hash in `docs/devlog/day-01.md`.

Dispatch, API validation, worker integration, end-to-end submission and the README row belong to Day 2.

### Planned commits
1. `feat(compute): add seeded Monte Carlo photon attenuation` (include the core tests in this layer).

### Acceptance criteria
- [x] Defaults are 1,000,000 photons, 1 cm thickness and mu of 1 per cm. Reject invalid values with `ValueError`. Require an integer photon count from 1 through 50,000,000, positive finite thickness, finite nonnegative mu and an optional nonnegative integer seed.
- [x] Return all 12 fields as plain Python values that pass `json.dumps(result, allow_nan=False)` — `n_photons`, `thickness`, `mu`, `seed`, `transmitted`, `absorbed`, `transmission_fraction`, `std_error`, `analytic_transmission`, `z_score`, `mean_free_path`, `runtime_seconds`.
- [x] Replaying the returned seed reproduces every field except runtime. Two chosen seeds yield different counts in a nondegenerate case.
- [x] Transmitted and absorbed counts sum to the input count across chunk boundaries. Zero mu transmits everything with zero z-score and null mean free path. An extremely opaque slab yields near-zero transmission and finite statistics.
- [x] Use the observed fraction for standard error and the analytic probability for the z-score denominator. Verify absolute z-score below 4 for several fixed seeds.
- [x] All baseline and new tests pass. Record the actual count.

### Concepts today
- Monte Carlo sampling estimates a probability by counting simulated outcomes.
- Exponential distances describe how far photons travel before absorption. Beer-Lambert predicts the fraction surviving a given thickness.
- A seed lets us replay a random stream. Chunking limits peak memory.
- Standard error describes sampling noise. A z-score measures deviation from the prediction in units of that noise.

### Risks and first checks
- Verified the rebase marker was empty, backed it up as .git/rebase-merge.empty-backup and switched to the phase branch.
- Existing workloads use a `run_` prefix and global random functions. Follow the specified function name and use `default_rng(seed)` for isolated reproducibility.
- Guard against division by zero when mu is zero or the analytic probability rounds to zero or one. Avoid flaky assertions based on random seeds.


## Done
Implemented the chunked simulation and verified seed replay, statistical agreement and strict JSON output. Extremely small positive mu values whose reciprocal overflows receive ValueError.

## Commits
- c2a5eb9 feat(compute): add seeded Monte Carlo photon attenuation
## Explanation
### Big picture
### Concepts
### Code walkthrough
### How to verify it yourself
### Interview questions I can now answer
### Gotchas
## Measured results
117 baseline, 18 focused and 135 full-suite tests passed locally. Both upstream dependency warnings also appeared at baseline.
## Problems & decisions
## Carry-over
## Ideas for later
