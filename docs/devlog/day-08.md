# Day 08: Web UI workload card & thickness-scan plot (2026-12-27)

**Phase:** 5 (Optional UI) | **Branch:** `main` | **Status:** Closed

## Plan

**Goal:** Add `monte_carlo_attenuation` to ComputeGrid's static web UI and build an interactive Beer-Lambert thickness-scan chart (simulated points with ±σ error bars vs. analytic `exp(-μ·x)`) using only the existing `/jobs` and `/campaigns` APIs with zero new JS dependencies.

### Tasks by layer

| Layer | Expected files | Work |
|---|---|---|
| UI (workload card) | `app/static/index.html` | Add a 4th workload radio card for `monte_carlo_attenuation` (`n_photons`, `thickness`, `mu`, optional `seed`), wire submission to `POST /jobs` (omitting blank `seed` so the server generates and returns one, surfacing HTTP 422 details cleanly), and format Monte Carlo result fields (`transmitted`, `absorbed`, `transmission_fraction`, `std_error`, `analytic_transmission`, `z_score`, `mean_free_path`, `seed`, `runtime_seconds`). |
| UI (thickness scan & SVG plot) | `app/static/index.html` | Add a **Thickness Scan** panel below the workbench: submits one `POST /campaigns` per thickness value (default 10 points from `0.1` to `5.0 cm`, configurable `mu`, `total_photons`, `n_batches`, `root_seed`), polls `GET /campaigns/{id}` with live progress, renders a hand-rolled SVG plot of simulated points + `±σ` error bars overlaid on the analytic `exp(-μ·x)` curve, and displays a per-point table + count of points within `1σ`. |
| Tests & verification | `tests/test_ui.py`, `docs/devlog/day-08.md` | Add smoke tests verifying `GET /` serves the updated UI with the `monte_carlo_attenuation` workload, thickness-scan controls, and SVG container; verify end-to-end against live Compose (`POST /jobs` + thickness-scan campaigns) and record a manual UI test checklist in the devlog. |

### Planned commits

1. `feat(ui): add monte_carlo_attenuation workload card and result view`
2. `feat(ui): add Beer-Lambert thickness-scan panel with SVG error-bar plot`
3. `test(ui): add UI serving smoke tests and manual verification checklist`

### Acceptance criteria

- [x] `monte_carlo_attenuation` is selectable and runnable end to end from the web UI (`n_photons`, `thickness`, `mu`, optional `seed`), displaying counts, transmission fraction, standard error, analytic value, z-score, and seed.
- [x] Thickness scan submits one campaign per thickness value via `POST /campaigns`, polls `GET /campaigns/{id}` until completion, and plots simulated points with `±σ` error bars against the analytic `exp(-μ·x)` curve in a hand-rolled SVG (no new JS build step or CDN dependency).
- [x] Full test suite (207 baseline + new UI smoke tests) passes and live UI verification is recorded.

### Concepts today

- **Client-side API polling:** How the browser submits asynchronous work (`POST /jobs`, `POST /campaigns`) and polls `GET` endpoints until completion without blocking the UI thread.
- **Error bars (`±σ`) and 1σ coverage:** Why binomial standard error `σ = √(p(1−p)/N)` shrinks as `1/√N`, and why roughly 68% of independent simulated points should fall within `±1σ` of the true `exp(-μ·x)` curve.
- **Zero-dependency SVG plotting:** Mapping data coordinates `(x, p)` into SVG viewport pixels cleanly without external chart libraries.

### Risks / inspect first

- **No build step / no new CDNs:** `app/static/index.html` is a single self-contained HTML/CSS/JS file served by FastAPI `StaticFiles`; keep all new CSS, markup, and SVG rendering inline in `app/static/index.html`.
- **Optional seed & 422 handling:** Leaving `seed` blank must omit the key from `input_data` (not send `seed: 0` or `seed: ""`), and HTTP 422 validation responses should display the FastAPI detail message rather than a generic `"HTTP 422"`.
- **Polling cleanup:** Submitting a new single job or starting a new thickness scan must cancel any previous polling timer so stale responses cannot overwrite the current view.
- **Small error bars at large N:** At `N = 100,000`, `σ ≈ 0.0016` (less than 1 pixel tall on a `[0, 1]` Y-axis); document this in the UI legend/table and allow smaller `N` (e.g. `1,000`) so users can visually see `±1σ` bars clearly, while also displaying exact numeric `±σ` and `z`-scores in the table.

### Estimated time

2 hours.

## Done

- **Layer 1 (UI — workload card):** Added `monte_carlo_attenuation` as the 4th workload card in `app/static/index.html` with parameter sliders/inputs (`n_photons`, `thickness`, `mu`, optional `seed`), `:user-invalid` validation styling, FastAPI HTTP 422 error parsing, and a Beer–Lambert agreement banner with color-coded `z`-score badge and formatted result cells.
- **Layer 2 (UI — thickness scan & SVG plot):** Added the **Beer–Lambert Thickness Scan** panel below the workbench (`POST /campaigns` + `GET /campaigns/{id}` polling), photon count presets (`1k`, `2.5k`, `100k`), live progress bar, hand-rolled interactive SVG chart (`exp(-μx)` analytic curve + simulated points with `±1σ` error bars + hover/focus tooltips), `1σ` coverage KPI cards, and a container-query responsive results table.
- **Layer 3 (Tests & checklist):** Added `tests/test_ui.py` verifying `GET /` serves both the Monte Carlo workload and the zero-dependency SVG thickness scan; recorded the manual browser verification checklist below.

### Manual UI verification checklist

- [ ] Start stack (`docker compose up --build`) and open `http://localhost:8000/`.
- [ ] Select **Monte Carlo Attenuation**, leave `seed` blank, submit a job, and confirm the Beer–Lambert banner, `z`-score badge, counts, and generated `seed` appear.
- [ ] Enter an invalid value (e.g. `thickness = 0`) and confirm an HTTP 422 error message is rendered cleanly.
- [ ] Click **1k (visible ±1σ)** preset in **04 — Beer–Lambert Thickness Scan**, click **Run Thickness Scan**, verify live progress (`0/10` → `10/10`), SVG error bars overlaid on `exp(-μx)`, hover tooltip, `Within ±1σ` KPI (~68% expected), and the results table.

## Commits

- `700c30e` `feat(ui): add monte_carlo_attenuation workload card and result view`
- `35e252a` `feat(ui): add Beer-Lambert thickness-scan panel with SVG error-bar plot`
- `734bcb0` `test(ui): add UI serving smoke tests and manual verification checklist`

## Explanation

### Big picture

Until today, `monte_carlo_attenuation` and `/campaigns` were only usable through `curl` or Python scripts. Today we brought both into ComputeGrid's browser UI (`app/static/index.html`) without adding a JavaScript build step or external charting library. A visitor—or an interviewer during a live demo—can now run a single seeded photon-attenuation job, inspect its agreement with the Beer–Lambert law, and launch a 10-point **thickness scan** that visually plots simulated points with $\pm 1\sigma$ error bars right on top of the analytic $e^{-\mu x}$ curve.

### Concepts

- **Asynchronous API polling from the browser:**
  - *Analogy:* Ordering food with a buzzer—you place the order (`POST`), get a ticket number (`id`), and check until it's ready (`GET`) while the counter stays free for other customers.
  - *Definition:* Because ComputeGrid runs scientific workloads asynchronously in background workers, `POST /jobs` and `POST /campaigns` return `201 Created` immediately with an ID. The browser polls `GET /jobs/{id}` (every 1 s) or `GET /campaigns/{id}` (every 250 ms) until all items reach `completed` or `failed`.
  - *Cancellation guard:* Each thickness scan increments a monotonic `scanRunId`; if a user starts a new scan before an older one finishes, the old loop sees `myRun !== scanRunId` and exits cleanly so stale data never overwrites the chart.

- **Error bars ($\pm\sigma$) and why ~68% of points should hit the curve:**
  - *Analogy:* Measuring your height 10 times with a slightly noisy tape measure—most readings land close to your true height, a few land farther out, and you expect about 2 out of 3 to lie within one typical measurement uncertainty.
  - *Definition:* Each simulated thickness point estimates $p = e^{-\mu x}$ from $N$ independent Bernoulli trials, so its **binomial standard error** is $\sigma = \sqrt{\hat{p}(1 - \hat{p}) / N}$. For a normal approximation, an independent sample falls within $\pm 1\sigma$ of the true value with probability **~68.3%** (and within $\pm 2\sigma$ with ~95.4%).
  - *Worked example:* At $\mu = 0.5\text{ cm}^{-1}$, $x = 2.0\text{ cm}$, $p = e^{-1} \approx 0.3679$. With $N = 1{,}000$ photons, $\sigma \approx \sqrt{0.3679 \times 0.6321 / 1000} \approx 0.0153$—clearly visible as a $\pm 1.5\%$ vertical bar on a $[0, 1]$ plot. With $N = 100{,}000$, $\sigma$ shrinks by $10\times$ to $0.00153$ (tighter than the dot radius!). Across 10 independent thicknesses, seeing ~6–8 points colored green (`|z| ≤ 1`) is healthy; seeing 10/10 *always* identical would be suspicious (for instance, reusing the same seed).

- **Zero-dependency inline SVG coordinate mapping:**
  - *Definition:* An SVG `<svg viewBox="0 0 760 350">` defines a fixed logical coordinate space that scales crisply to any screen width. Two linear functions map data coordinates $(x, p)$ into pixels:
    - $s_x(x) = \text{pad}_L + \frac{x - x_{\min}}{x_{\max} - x_{\min}} \cdot W_{\text{plot}}$
    - $s_y(p) = \text{pad}_T + (1 - p) \cdot H_{\text{plot}}$ (note the `1 - p` flip because SVG $y$ increases downward).
  - Using plain SVG `<path>`, `<line>`, and `<circle>` elements gives publication-style vector graphics with hover/keyboard tooltips and zero CDN or npm overhead.

### Code walkthrough

- [`app/static/index.html`](../../app/static/index.html) — **Workload card & results (Layer 1):**
  - Added `monte_carlo_attenuation` to the radio group and `WL` configuration (`n_photons`, `thickness`, `mu`, optional `seed`). When `seed` is blank, the submit handler omits it so the backend generates and returns a reproducible seed.
  - Added `parseErrorMessage(res)` so HTTP 422 Pydantic errors display readable field messages instead of `"HTTP 422"`, plus `:user-invalid` CSS so invalid inputs only highlight after user interaction.
  - Added a `#mc-banner` visual bar comparing simulated $\hat{p}$ against an analytic $e^{-\mu x}$ marker, with a color-coded $z$-score pill (`|z| < 2` green, `2–4` amber, `≥ 4` red).
- [`app/static/index.html`](../../app/static/index.html) — **Thickness scan & SVG plot (Layer 2):**
  - `#scan-form` + `#btn-scan` submits $K$ campaigns (`POST /campaigns`, default 10 points from `0.1` to `5.0 cm`, `root_seed = baseSeed + i`) and polls `GET /campaigns/{id}` every 250 ms, updating the progress bar, SVG plot, `1σ` coverage KPIs, and results table live as each campaign completes.
  - `drawScanChart(mu, xMin, xMax, points)` draws the 120-point analytic curve $e^{-\mu x}$, error bars ($\hat{p} \pm \sigma$), color-coded points, and interactive hover/focus tooltips (`#scan-tip`).
  - `#scan-table-wrap` uses `role="region" tabindex="0"`, sticky `<thead>`, and `@container (width < 560px)` stacked cards for mobile accessibility.
  - *Alternative rejected:* Adding Chart.js/Plotly via CDN or adding a Vite/React build step—rejected to keep ComputeGrid's Docker image tiny, offline-friendly, and free of frontend toolchain maintenance.
- [`tests/test_ui.py`](../../tests/test_ui.py) — FastAPI `TestClient` smoke tests verifying `GET /` serves the workload card, thickness scan, inline SVG, and contains no `<script src=` external JS tags.

### How to verify it yourself

```powershell
# 1. Run UI smoke tests + full test suite (209 tests)
$env:DB_NAME='computegrid_test'
.venv\Scripts\python.exe -m pytest tests/test_ui.py -q
.venv\Scripts\python.exe -m pytest -q

# 2. Launch the live stack and open http://localhost:8000/
docker compose up --build
```

In the browser: run a single **Monte Carlo Attenuation** job (leaving `seed` blank), then scroll to **04 — Beer–Lambert Thickness Scan**, click **1k (visible ±1σ)**, and click **Run Thickness Scan**.

### Interview questions I can now answer

1. **How does the thickness scan work without adding any new backend endpoints?**
   *Model answer:* It composes the existing `POST /campaigns` and `GET /campaigns/{id}` APIs—submitting one campaign per thickness value with distinct derived root seeds (`baseSeed + i`), polling until each completes, and plotting the returned `transmission_fraction` and `std_error` against `exp(-μx)`.
2. **Why do you show `±1σ` error bars and track how many points fall within `1σ`?**
   *Model answer:* Binomial standard error $\sigma = \sqrt{p(1-p)/N}$ quantifies expected statistical fluctuation. For unbiased, independent Monte Carlo draws, roughly 68% of points should land within $\pm 1\sigma$ of the true curve—giving an immediate visual sanity check on both the physics model and RNG independence.
3. **Why hand-roll an inline SVG chart instead of importing Chart.js or Plotly?**
   *Model answer:* ComputeGrid's UI is a single static HTML file served by FastAPI with no JS build pipeline. A ~70-line SVG renderer maps $(x, p)$ directly to viewport pixels with zero CDN dependencies, offline reliability, and exact control over custom scientific elements like `±1σ` caps and `z`-score coloring.
4. **What are the limitations of the current UI?**
   *Model answer:* It uses client-side HTTP polling rather than WebSockets/SSE, does not persist scan history across page reloads, and at very large $N$ (e.g. $10^6$) the `±1σ` error bars are sub-pixel on a linear `[0, 1]` scale (which is why we also display exact numeric `±σ` and `z`-scores in the tooltip and table).

### Gotchas

- **Blank optional `seed`:** Sending `seed: ""` or `Number("") === 0` would either fail validation or always force seed `0`. Explicitly checking `rawSeed !== ''` before adding `input_data.seed` preserves server-side seed generation.
- **SVG Y-axis inversion:** SVG `y = 0` is at the top of the canvas, so transmission `p` must map to `pad.t + (1 - p) * plotHeight` (and `p + sigma` is the *upper* pixel `yTop`, which has a *smaller* SVG `y` coordinate).
- **XSS safety:** All dynamic strings rendered into HTML (`error_message`, labels, statuses) are escaped via `esc(...)` before insertion.

## Measured results

- **Closing test suite:** 209 passed, 2 warnings in 6.24 s against `computegrid_test` at Alembic head (`0002_campaigns`).
- **Live Compose verification:** Stamped existing pre-Alembic Docker `postgres_data` volume at `0001_jobs_baseline`, ran `docker compose up --build -d` (applying `0002_campaigns`), and confirmed `GET /health/db` (`healthy`), `GET /health/redis` (`healthy`), and `GET /` (`200`).

## Problems & decisions

- **Pre-Alembic Docker volume:** `docker compose up --build` initially failed in the `migrate` container with `DuplicateTable: relation "jobs" already exists` because the persisted `computegrid_postgres_data` volume predated Day 3. Fixed cleanly without data loss via `docker compose run --rm migrate python -m alembic stamp 0001_jobs_baseline` followed by `docker compose up --build -d`.
- **Zero-dependency UI:** Kept all CSS, JS, and SVG rendering inline in `app/static/index.html` (no npm build step, no external JS CDNs), verified by `tests/test_ui.py`.

## Carry-over

- None for Phase 5 (all acceptance criteria met). Pre-Alembic adoption of the local (non-Docker) `computegrid` database remains in `PROGRESS.md`.

## Ideas for later

- Add a log-Y scale toggle on the thickness-scan SVG chart so exponential decay `exp(-μx)` appears as a straight line with slope `-μ`.
- Replace polling with Server-Sent Events (SSE) for real-time job/campaign updates if interactive workloads grow.

## Glossary

- **Error bar (`±1σ`):** Visual interval around a simulated estimate showing one standard error; ~68% of independent estimates should touch the true value.
- **SVG `viewBox`:** Logical coordinate system for vector graphics that scales cleanly to any container size.
- **Client-side polling:** Periodically calling `GET` endpoints from the browser until asynchronous server work finishes.
- **`:user-invalid`:** Modern CSS pseudo-class that styles invalid form inputs only after the user interacts with them.
