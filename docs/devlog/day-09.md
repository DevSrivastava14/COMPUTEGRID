# Day 09: Scientific validation plots, README refresh & CV claims (2026-12-27)

**Phase:** 6 (Validation and docs) | **Branch:** `main` | **Status:** In progress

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

- [ ] `validation/error_scaling.py` and `validation/zscore_distribution.py` run reproducibly from fixed seeds, commit their raw JSON outputs, and generate `docs/validation/error-scaling.png` and `docs/validation/zscore-distribution.png` with measured slope and `z`-statistics reported honestly.
- [ ] `README.md` reflects the real final architecture (`BLPOP`, Alembic, campaigns, 4 workloads, UI thickness scan), embeds validation and benchmark evidence, ticks completed roadmap items, and shows the real passing test count from an actual run.
- [ ] `docs/cv-claims.md` contains only verified claims with explicit pointers to committed evidence (files, plots, commits), plus modest CV/paper wording.
- [ ] Full test suite (209 baseline + new validation tests) passes cleanly.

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

## Explanation

### Big picture

### Concepts

### Code walkthrough

### How to verify it yourself

### Interview questions I can now answer

### Gotchas

## Measured results

- **`1/√N` error scaling** (`validation/results/error-scaling.json`): `N = 10^3` to `10^6`, `R = 200` seeds per `N`, `μ = 0.5 cm⁻¹`, `x = 2.0 cm`, `root_seed = 202609` → OLS log-log slope = **`-0.5024`** (theoretical `-0.5000`).
- **`z`-score normality** (`validation/results/zscore-distribution.json`): `N = 10^5`, `R = 1,000` independent seeds, `μ = 0.5 cm⁻¹`, `x = 2.0 cm`, `root_seed = 202610` → `mean = +0.0031`, `std = 1.0083`, `683 / 1000` (`68.3%`) within `±1σ`, `950 / 1000` (`95.0%`) within `±2σ`, `max |z| = 3.28`, `0` beyond `4σ`.
- **Tests:** **214 passed, 2 warnings** in 4.26 s against `computegrid_test` at Alembic head.

## Problems & decisions

## Carry-over

## Ideas for later
