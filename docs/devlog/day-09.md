# Day 09: Scientific validation plots, README refresh & CV claims (2026-12-27)

**Phase:** 6 (Validation and docs) | **Branch:** `main` | **Status:** Closed

## Plan

**Goal:** Produce reproducible scientific validation plots (`1/√N` error scaling and `z`-score normality) from committed data, update `README.md` to reflect ComputeGrid's real final state and test count, and create an evidence-backed `docs/cv-claims.md`.

### Tasks by layer

| Layer | Expected files | Work |
|---|---|---|
| Validation scripts & plots | `validation/error_scaling.py`, `validation/zscore_distribution.py`, `validation/results/error-scaling.json`, `validation/results/zscore-distribution.json`, `docs/validation/error-scaling.png`, `docs/validation/zscore-distribution.png`, `tests/test_validation_scripts.py` | Build two deterministic, cross-platform validation scripts using `monte_carlo_attenuation`: (1) `error_scaling.py` across `N = 10^3 ... 10^6` (`R = 200` fixed seeds each), fitting the empirical log-log slope (expect `≈ −0.5`) against `√(p(1−p)/N)`; (2) `zscore_distribution.py` across `R = 1000` fixed seeds at `N = 10^5`, reporting mean, std, `±1σ`/`±2σ` coverage, and overlaying `N(0, 1)`. Save raw JSON data, render publication-quality PNGs, and add unit tests for the statistics/slope/rendering helpers. |
| Docs (README & claims) | `README.md`, `docs/cv-claims.md`, `app/static/index.html` (test count stat only, if desired) | Update `README.md`: real final test count in badge and Testing section, `BLPOP` in Architecture diagram & Job Lifecycle, 4 workloads + thickness-scan UI description, **Validation** section embedding both new plots with measured slope & `z`-stats, **Benchmarks** section linking Phase 3 scaling plots and Phase 4 `BLPOP` table from `docs/benchmarks.md`, updated Project Structure tree, and Roadmap ticks. Create `docs/cv-claims.md` containing **only verified** claims with exact file/plot/commit pointers plus modest CV and paper wording. |

### Planned commits

1. `feat(validation): add 1/sqrt(N) error-scaling and z-score validation scripts, data, plots, and tests`
2. `docs(readme): update README with validation plots, benchmarks, BLPOP, and real test count`
3. `docs(claims): add evidence-backed CV and paper claims ledger`

### Acceptance criteria

- [x] `validation/error_scaling.py` and `validation/zscore_distribution.py` run reproducibly from fixed seeds, commit their raw JSON outputs, and generate `docs/validation/error-scaling.png` and `docs/validation/zscore-distribution.png` with measured slope and `z`-statistics reported honestly.
- [x] `README.md` reflects the real final architecture (`BLPOP`, Alembic, campaigns, 4 workloads, UI thickness scan), embeds validation and benchmark evidence, ticks completed roadmap items, and shows the real passing test count from an actual run.
- [x] `docs/cv-claims.md` contains only verified claims with explicit pointers to committed evidence (files, plots, commits), plus modest CV/paper wording.
- [x] Full test suite (209 baseline + new validation tests) passes cleanly.

### Concepts today

- **Verification vs. validation:** Verification asks "did we build the code right?" (unit tests, edge cases); validation asks "does the statistical output match the physics?" (`1/√N` convergence, `N(0, 1)` `z`-scores).
- **Log-log plots and reading a slope of `−0.5`:** Why taking `log(σ) = log(c) − 0.5 log(N)` turns a `1/√N` power law into a straight line whose slope directly measures the convergence exponent.
- **Standard normal `z`-score distribution:** Why 1,000 independent runs should yield `mean ≈ 0` and `std ≈ 1`—and what bias (`mean ≠ 0`) or RNG correlation/underdispersion (`std ≠ 1`) would look like.
- **Claims vs. evidence:** Separating verifiable engineering statements (backed by committed raw data, plots, and commits) from unmeasured assertions.

### Risks / inspect first

- **Runtime of `error_scaling.py` at `N = 10^6`, `R = 200`:** That is `2 × 10^8` total photons. At Day 5's measured ~0.38 s per `5 × 10^7` photons, `2 × 10^8` photons should take ~2–4 seconds in vectorized NumPy—fast and clean!
- **Runtime of `zscore_distribution.py` at `N = 10^5`, `R = 1000`:** That is `10^8` total photons (~1–2 seconds).
- **Matplotlib availability:** Already installed in `.venv` via `requirements-dev.txt` (used on Day 6 for `plot_scaling.py`); use non-interactive `Agg` backend so scripts run headlessly on Windows and CI.
- **Exact test count:** Update the `README.md` badge and Testing section *after* `tests/test_validation_scripts.py` is added and the full suite is run so the count matches reality to the exact number.

### Estimated time

2–2.5 hours.

## Done

- **Layer 1 (Validation scripts, data, plots & tests):** Added `validation/error_scaling.py` and `validation/zscore_distribution.py`, generated committed JSON datasets (`validation/results/error-scaling.json`, `validation/results/zscore-distribution.json`) and plots (`docs/validation/error-scaling.png`, `docs/validation/zscore-distribution.png`), and added 5 unit tests in `tests/test_validation_scripts.py`.
- **Layer 2 (README refresh):** Updated `README.md` with the real test count (`214 passing`), `BLPOP` architecture & lifecycle, 4 workloads + UI thickness scan, embedded validation & scaling plots, `BLPOP` latency results, updated project structure, and ticked roadmap items.
- **Layer 3 (CV & paper claims):** Created `docs/cv-claims.md` with 8 strictly evidence-backed claims, exact file/plot/commit pointers, and modest suggested CV and paper wording.

## Commits

- `357607d` `feat(validation): add 1/sqrt(N) error-scaling and z-score validation scripts, data, plots, and tests`
- `33be981` `docs(readme): update README with validation plots, benchmarks, BLPOP, and real test count`
- `326da07` `docs(claims): add evidence-backed CV and paper claims ledger`
- `53da161` `docs(readme): replace UI screenshots with updated Monte Carlo and thickness-scan views`

## Explanation

### Big picture

Unit tests prove that our code obeys our own rules, but in scientific computing—especially for a CERN application—you also have to prove that the **statistical behavior of the simulation matches the physics**. Today we turned ComputeGrid's engineering work into an auditable scientific portfolio: two reproducible validation plots (`1/√N` error scaling and `z`-score normality) generated from committed raw data, a refreshed `README.md` showing the real final system and test count (`214`), and a `docs/cv-claims.md` ledger where every single bullet you put on a CV or paper links directly to proof.

### Concepts

- **Verification vs. validation:**
  - *Analogy:* Verification checks that a kitchen scale's buttons work and it turns on without crashing; validation puts a certified 1 kg weight on it 200 times and checks whether the readings average 1.000 kg with the expected spread.
  - *Definition:* **Verification** asks *"did we build the code right?"* (unit tests, 422 validation, edge cases like `mu = 0`). **Validation** asks *"does the simulation reproduce the right statistical distribution?"* (`1/√N` convergence and `N(0, 1)` `z`-scores).

- **Log-log plots and reading a slope of `−0.5`:**
  - *Analogy:* If a quantity shrinks by 10× every time you increase effort by 100×, plotting raw numbers crushes the small values against the axis. Taking `log10` of both axes stretches every order of magnitude equally and turns any power law into a straight line.
  - *Definition:* Binomial standard error is $\sigma(N) = \sqrt{p(1-p)} \cdot N^{-1/2}$. Taking $\log_{10}$ of both sides gives:
    $$\log_{10}(\sigma) = \log_{10}\!\sqrt{p(1-p)} - 0.5\,\log_{10}(N)$$
    So the slope of $\log_{10}(\sigma)$ vs. $\log_{10}(N)$ is **$-0.5$**.
  - *Worked example from today:* At $\mu = 0.5\text{ cm}^{-1}$, $x = 2.0\text{ cm}$ ($p = e^{-1} \approx 0.3679$), our empirical std across $R = 200$ independent runs shrank from `0.01550` at $N = 10^3$ to `0.00499` at $N = 10^4$ to `0.00148` at $N = 10^5$ to `0.000458` at $N = 10^6$—almost exactly $10\times$ smaller per $100\times$ more photons! Fitting a line to all 7 log-log points gave slope **`-0.5024`** (vs. `-0.5000`).

- **Standard normal `z`-score distribution (`N(0, 1)`):**
  - *Definition:* For each run $i$, $z_i = (\hat{p}_i - p) / \sqrt{p(1-p)/N}$. Across $R = 1{,}000$ independent runs at $N = 10^5$, an unbiased, independent Monte Carlo simulator should produce `mean ≈ 0` and `std ≈ 1`.
  - *What bugs look like here:* A biased formula (e.g. `<` instead of `>` or wrong `scale`) shifts `mean` away from `0`. Correlated or repeated random streams distort `std` away from `1` or create spikes in the histogram.
  - *Worked example from today:* Our 1,000 runs produced `mean = +0.0031`, `std = 1.0083`, `683 / 1000` (`68.3%`, theoretical `68.3%`) within `±1σ`, `950 / 1000` (`95.0%`, theoretical `95.4%`) within `±2σ`, and `max |z| = 3.28` (`0` outliers above `4σ`).

- **Claims vs. evidence:**
  - *Definition:* A **claim** is what you say in an interview or CV ("reduced queue wait by ~95×"); **evidence** is the committed script, raw JSON, plot, and commit hash that anyone can inspect and rerun to verify it. Keeping `docs/cv-claims.md` strictly evidence-backed prevents accidental exaggeration and makes technical interviews effortless.

### Code walkthrough

- [`validation/error_scaling.py`](../../validation/error_scaling.py): Runs `monte_carlo_attenuation` across 7 log-spaced photon counts (`10^3` to `10^6`) with `R = 200` unique `SeedSequence` streams per `N` (`batch_index = n_idx * repeats + r`), computes sample std (`ddof=1`), fits the log-log OLS slope (`fit_loglog_slope`), writes `validation/results/error-scaling.json`, and renders `docs/validation/error-scaling.png` via headless Matplotlib (`Agg`). Supports `--from-json` to regenerate the figure without re-simulating.
- [`validation/zscore_distribution.py`](../../validation/zscore_distribution.py): Runs `R = 1,000` independent `SeedSequence` streams at `N = 10^5`, computes distribution statistics (`summarize_zscores`), writes `validation/results/zscore-distribution.json`, and plots a normalized histogram overlaid with the exact `N(0, 1)` PDF (`docs/validation/zscore-distribution.png`).
- [`tests/test_validation_scripts.py`](../../tests/test_validation_scripts.py): Verifies `fit_loglog_slope` recovers `-0.5` exactly on synthetic data, rejects invalid inputs, checks deterministic repeatability of both runners, verifies `summarize_zscores`, and confirms both plotters produce valid PNGs.
- [`README.md`](../../README.md) & [`docs/cv-claims.md`](../cv-claims.md): Updated all diagrams (`BLPOP`), test counts (`214`), roadmap ticks, embedded plots, and compiled 8 strictly verified claims with modest CV and paper wording.

### How to verify it yourself

```powershell
# 1. Regenerate both validation plots directly from committed JSON
.venv\Scripts\python.exe -m validation.error_scaling --from-json validation/results/error-scaling.json
.venv\Scripts\python.exe -m validation.zscore_distribution --from-json validation/results/zscore-distribution.json

# 2. Run validation tests and the full 214-test suite
$env:DB_NAME='computegrid_test'
.venv\Scripts\python.exe -m pytest tests/test_validation_scripts.py -q
.venv\Scripts\python.exe -m pytest -q
```

### Interview questions I can now answer

1. **How did you validate that your Monte Carlo simulation is statistically correct, not just crash-free?**
   *Model answer:* Beyond unit tests, we ran two statistical validations against the analytic Beer–Lambert law: a `1/√N` error-scaling sweep (`N = 10^3–10^6`, `R = 200` seeds each) yielding a log-log slope of `-0.5024` (expected `-0.5000`), and a 1,000-seed `z`-score test at `N = 10^5` yielding `mean = +0.0031`, `std = 1.0083`, and `68.3%` within `±1σ`.
2. **Why plot error scaling on log-log axes?**
   *Model answer:* Because $\sigma \propto N^{-1/2}$ becomes a straight line $\log \sigma = \text{const} - 0.5\log N$ on log-log axes, making the convergence exponent directly measurable by linear regression across four orders of magnitude.
3. **What would a bug in the RNG seeding or physics formula look like in the `z`-score histogram?**
   *Model answer:* A physics bias shifts the histogram's mean away from 0; correlated or reused random streams shrink or distort the spread (`std ≠ 1`) or produce repeated values instead of a smooth bell curve.
4. **What are the honest scope limits of ComputeGrid's physics model?**
   *Model answer:* It is a 1D pure-absorption slab model inspired by detector attenuation—not a full 3D particle transport toolkit like Geant4 (no scattering, secondary particles, or complex geometry). Its purpose is to validate distributed seeding, parallel scaling, and reproducible scientific workflows.

### Gotchas

- **Unique `batch_index` across `N`:** In `error_scaling.py`, reusing `batch_index = 0..199` for every `N` would make smaller-`N` runs share a prefix of the exact same random stream as larger-`N` runs! Using `batch_index = n_idx * repeats + r` ensures all 1,400 runs across all 7 photon counts are genuinely independent.
- **Headless Matplotlib backend:** Explicitly calling `matplotlib.use("Agg")` before importing `pyplot` prevents GUI backend errors on headless Linux CI or Windows terminals.

## Measured results

- **`1/√N` error scaling** (`validation/results/error-scaling.json`): `N = 10^3` to `10^6`, `R = 200` seeds per `N`, `μ = 0.5 cm⁻¹`, `x = 2.0 cm`, `root_seed = 202609` → OLS log-log slope = **`-0.5024`** (theoretical `-0.5000`).
- **`z`-score normality** (`validation/results/zscore-distribution.json`): `N = 10^5`, `R = 1,000` independent seeds, `μ = 0.5 cm⁻¹`, `x = 2.0 cm`, `root_seed = 202610` → `mean = +0.0031`, `std = 1.0083`, `683 / 1000` (`68.3%`) within `±1σ`, `950 / 1000` (`95.0%`) within `±2σ`, `max |z| = 3.28`, `0` beyond `4σ`.
- **Tests:** **214 passed, 2 warnings** in 4.26 s against `computegrid_test` at Alembic head.

## Problems & decisions

- **Unique `batch_index` across photon counts:** Used `batch_index = n_idx * repeats + r` in `validation/error_scaling.py` so all 1,400 runs across `N = 10^3 ... 10^6` use independent `SeedSequence` streams rather than overlapping prefixes.
- **Updated README screenshots:** Replaced the 3 legacy `.png` screenshots in `docs/screenshots/` with 5 updated `.jpg` captures of the new UI (embedding the 4 strongest in `README.md` and linking the campaign results table to keep the README crisp).

## Carry-over

- None for Phases 1–6 (all core + optional UI acceptance criteria complete). Optional Phase 7 (C++ core, Days 10–13) remains available if Dev chooses to pursue it.

## Ideas for later

- If optional Phase 7 (C++ core, Days 10–13) is implemented later, revisit `README.md`, `docs/benchmarks.md`, and `docs/cv-claims.md` to add the Python-vs-C++ parity and performance results.

## Glossary

- **Verification vs. validation:** Verification checks code correctness against specs; validation checks statistical/scientific agreement with the underlying physical model.
- **Log-log plot:** A plot where both axes use logarithmic scales, turning a power law $y = c N^\alpha$ into a straight line of slope $\alpha$.
- **OLS (Ordinary Least Squares):** Linear regression minimizing the sum of squared vertical residuals; used here to estimate the empirical convergence exponent.
- **Standard normal `N(0, 1)`:** Normal distribution with mean 0 and standard deviation 1; the expected distribution of `z`-scores for an unbiased estimator.
