# Day 08: Web UI workload card & thickness-scan plot (2026-12-27)

**Phase:** 5 (Optional UI) | **Branch:** `main` | **Status:** In progress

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

- [ ] `monte_carlo_attenuation` is selectable and runnable end to end from the web UI (`n_photons`, `thickness`, `mu`, optional `seed`), displaying counts, transmission fraction, standard error, analytic value, z-score, and seed.
- [ ] Thickness scan submits one campaign per thickness value via `POST /campaigns`, polls `GET /campaigns/{id}` until completion, and plots simulated points with `±σ` error bars against the analytic `exp(-μ·x)` curve in a hand-rolled SVG (no new JS build step or CDN dependency).
- [ ] Full test suite (207 baseline + new UI smoke tests) passes and live UI verification is recorded.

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

## Explanation

### Big picture

### Concepts

### Code walkthrough

### How to verify it yourself

### Interview questions I can now answer

### Gotchas

## Measured results

## Problems & decisions

## Carry-over

## Ideas for later
