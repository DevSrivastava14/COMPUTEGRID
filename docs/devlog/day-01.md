# Day 01: Seeded photon attenuation (2026-12-22)
**Phase:** 1 (core and unit tests) | **Branch:** `feat/phase-1-mc-workload` | **Status:** Closed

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
- aab9ffd docs(devlog): record Day 1 build and test results
- Local tag `day-01` identifies the closing documentation commit.
## Explanation
### Big picture

Imagine adding a second tinted sheet behind the first. Only photons that cross the first sheet reach the second. If each identical sheet transmits half the incoming light, two together transmit one quarter. ComputeGrid's new Python function models this compounding loss in a uniform slab. It gives future workers a detector-inspired calculation with a known answer and a seed they can record for replay. Day 2 connects the function to job submission and worker dispatch.

### Concepts

The absorption rate per centimetre is called **mu**. The average distance a photon travels before absorption is its **mean free path**, equal to 1/mu for positive mu. With a constant absorption rate, the distance to absorption follows an exponential distribution. One way to sample that distance is to draw a uniform random number U between zero and one and calculate -ln(U)/mu. This is inverse-transform sampling. NumPy supplies an exponential sampler directly.

For mu = 0.5 per cm, the mean free path is 2 cm. A **mean** describes many photons. Individual photons can travel shorter or longer distances. For a 2 cm slab, the Beer-Lambert law gives a survival probability of exp(-0.5 × 2) = 0.367879. The simulation samples individual distances and counts how often a photon crosses the slab. Estimating a quantity by repeated random trials is the Monte Carlo method.

In a local run with 1,000 photons and seed 42, 377 crossed and 623 were absorbed. The measured transmission was 37.7%. With two possible outcomes per independent photon, the **binomial standard error** of the fraction is sqrt(p × (1-p) / N). Using the observed fraction gives an estimated error of 1.53 percentage points. Using the theoretical probability gives the expected spread for testing the model. The observed result was 0.60 of those standard errors above the prediction, its **z-score**. Multiplying the photon count by four halves the expected sampling error.

### Code walkthrough

1. In `app/compute.py`, `monte_carlo_attenuation` validates the photon count and seed. Its local `coefficient` helper checks that thickness and mu are finite numbers, then the caller enforces positive thickness. The function returns the chosen seed even when it generated one itself.
2. A local `default_rng(seed)` owns the random stream for this run. Legacy global NumPy random calls share state with other callers. The function samples distances in units of mean free paths, so the comparison is `distances > mu * thickness`. For the example above the threshold is 1. The generator advances continuously across chunks of up to one million photons. Only the running count must survive each chunk.
3. The function derives absorbed photons by subtraction, computes the observed fraction and theoretical prediction, and returns ordinary Python values suitable for JSON. For mu = 0 every photon crosses and the result represents the unbounded mean free path as JSON null. The timer measures elapsed execution time, which can vary on replay.
4. In `tests/test_monte_carlo.py`, the replay test repeats the automatically generated seed. The multi-chunk test uses 1,000,037 photons, so a final chunk of 37 catches remainder errors. It compares the exact count with a single draw measured in centimetres and separately checks agreement with the physical law for three fixed seeds. Other cases cover distinct seeds, transparent and opaque slabs, invalid inputs and strict JSON serialization.
5. `PROGRESS.md` records the local test counts and phase checklist. This devlog records how to reproduce and interpret the calculation.

### How to verify it yourself

Run these PowerShell commands from the COMPUTEGRID repository with its configured test database available.

```powershell
.\.venv\Scripts\python.exe -c "from app.compute import monte_carlo_attenuation as run; print(run(dict(n_photons=1000, mu=0.5, thickness=2, seed=42)))"
.\.venv\Scripts\python.exe -m pytest -q tests/test_monte_carlo.py
.\.venv\Scripts\python.exe -m pytest -q
```

### Gotchas

Reseeding at each chunk would replay the same photons. Fixed test seeds make failures repeatable. Different seeds can still produce the same total by chance. With very small positive mu, the implementation rejects values whose reciprocal exceeds floating-point range. For very opaque slabs, the theoretical transmission can round to zero. The implementation returns a zero z-score when its theoretical standard error is zero.

### Interview questions I can now answer

- **Why simulate a problem with a formula?** The formula provides an independent prediction against which to check the sampling, units and counting.
- **How do you replay a job?** Use the returned seed and the same inputs in the same NumPy environment. Every scientific result repeats, while elapsed time can change.
- **How do you bound memory?** Sample at most one million distances per iteration, count survivors and add that count to the total.
- **What limits the physics?** The model assumes independent photons and uniform, pure absorption. Detector geometry, scattering and energy-dependent interactions would require additional physics.

**Check your understanding**

1. Why does a 2 cm slab transmit some photons when the mean free path is also 2 cm?
   The mean is an average over many photons. Individual absorption distances can exceed 2 cm. With mu = 0.5 per cm, the chance of crossing is exp(-1), about 36.8%.
2. If a run grows from 1,000 to 4,000 photons with the same material and thickness, what happens to the expected transmission fraction and its standard error?
   The expected fraction stays at 36.8%. Standard error scales as 1/sqrt(N), so quadrupling N halves it, from about 1.52 to 0.76 percentage points.

## Measured results
117 baseline, 18 focused and 135 full-suite tests passed locally. Both upstream dependency warnings also appeared at baseline.
The closing run passed all 135 tests with the same two warnings in 2.64 seconds.
## Problems & decisions
The empty Git rebase marker was backed up before creating the phase branch. The original untracked playbook remains local. Day 1 verification used the local PostgreSQL-backed suite.
## Carry-over
All Day 1 criteria met. Day 2 covers dispatch, submission validation, worker completion and the README workload row.
## Ideas for later
None recorded.

## Glossary

- **Optical depth** is mu times thickness, the slab thickness measured in mean free paths.
- **Seed** is the starting input for a reproducible pseudorandom sequence.
- **Transmission fraction** is the number of photons crossing the slab divided by the total entering it.
- **Standard error** describes the typical run-to-run variation of an estimated fraction.
- **Z-score** expresses the difference from the theoretical fraction in theoretical standard errors.
