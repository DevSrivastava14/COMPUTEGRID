# Day 04 — Reproducible Monte Carlo campaigns (2026-12-23)

**Phase:** 2 | **Branch:** `main` | **Status:** Closed on 2026-12-23

## Plan

### Goal

Submit one photon attenuation campaign, distribute its photons exactly across independently seeded jobs and retrieve a result that stays reproducible across worker execution orders.

### Layers and planned commits

| Layer | Expected files | Work and commit preview |
|---|---|---|
| Compute | `app/compute.py`, `tests/test_monte_carlo.py` | Accept a root seed and batch index together as an alternative to a standalone seed. Test the sampled stream against NumPy's spawned child at the same index and retain standalone replay. `feat(compute): derive reproducible batch streams` |
| Campaign logic | `app/campaigns.py`, `tests/test_campaigns.py` | Implement exact integer splitting, status derivation and aggregation of completed batches. Reuse the attenuation statistics where practical. `feat(campaigns): split photons and aggregate completed batches` |
| API and worker integration | `app/schemas.py`, `app/routers/campaigns.py`, `app/main.py`, `tests/test_campaign_api.py` | Add POST and GET routes, enqueue committed job IDs, then exercise real worker processing in different orders against PostgreSQL. `feat(api): submit and retrieve attenuation campaigns` |
| Documentation | `README.md`, `docs/devlog/day-04.md`, `PROGRESS.md` | Document inputs, responses, status rules and a measured end-to-end example. `docs(campaigns): document submission and partial results` |

### Acceptance criteria

- [x] Split 1,003 photons across four batches as 251, 251, 251 and 250. Assign the remainder to the earliest batch indices. Enforce positive sizes, at most 1,000 batches and the existing 50-million-photon limit per job.
- [x] Use `SeedSequence(entropy=root_seed, spawn_key=(batch_index,))`. Verify distinct child streams and equivalence to `SeedSequence(root_seed).spawn(K)[i]`. Reject ambiguous or incomplete seed inputs. Preserve the existing standalone result contract.
- [x] POST returns HTTP 201 with the campaign ID and a replayable root seed. Store the campaign and all jobs in one database transaction. Test that validation returns 422 without side effects, a database failure leaves no partial campaign, and enqueueing starts only after commit.
- [x] GET returns 404 for an unknown ID. Report completed/total progress and a status derived from the batch rows. Any failed batch takes precedence. All completed means completed, all queued means queued, and other active combinations mean running.
- [x] Mark incomplete results partial. Until the first completion, return zero counts and leave sample-dependent statistics undefined. Thereafter sum transmitted and absorbed photons from completed batches, then compute transmission fraction, observed standard error, analytic transmission and z-score. Check a case with unequal batch sizes and a failed batch.
- [x] Process two campaigns with identical parameters, batch count and root seed in opposite orders. Compare scientific totals, check them against the individual jobs, and exercise the transparent-slab edge case.
- [x] Use a migrated test database, run focused and full suites for each layer, and verify a complete campaign through Compose. Record actual responses and counts. Commit and push directly to main and verify CI.

### Concepts

- A batch index gives each job a stable random stream across scheduling and retries.
- Summed counts weight each photon equally when batch sizes differ.
- A partial aggregate uses the number of photons in completed batches as its denominator.
- A database transaction keeps campaign and job creation together. Redis publication happens afterward.

### Risks and first checks

The Day 3 schema already supplies the indexed campaign foreign key. Confirm the test database is at `0002_campaigns`. Convert the stored decimal root seed to an exact Python integer before building job JSON. Register the new router before the static root mount. Document the existing failure window if Redis becomes unavailable after commit, including the possibility that only some IDs reached the queue.

## Done

Delivered seeded batch execution, exact splitting, campaign submission and retrieval. The API derives status and pooled statistics from the jobs visible to a single batch query. Existing worker claiming, retries and job storage handle each batch.

## Commits

- `293169c` — Day 4 plan.

- `7e26f29` — Batch random streams. 24 focused and 155 full-suite tests passed.
- `e5f30e5` — Photon accounting and partial statistics. 32 focused and 163 full-suite tests passed.
- `3dc0979` — Campaign API and worker integration. 43 focused and 174 full-suite tests passed.
- `a24dcef` — Campaign documentation and live results.
- `504558a` — Day 4 walkthrough.
- Tag `day-04` identifies the closing commit.

## Explanation

### Big picture

Imagine two lab assistants sharing a tray of samples. Each sample needs to be counted once, each assistant needs distinct observations, and the final percentage must give every sample equal weight. A ComputeGrid campaign does this for a simulated experiment. The campaign records the whole request. Each batch is an ordinary job that a worker can claim and retry.

### Concepts and worked example

The submitted campaign had 1,003 photons, four batches and root seed 42. Integer division gives 250 photons per batch with three left over. Giving one extra photon to each of the first three batch indices yields 251, 251, 251 and 250. Two worker containers can process those four jobs as capacity becomes available.

The root seed is the shared starting value for deriving streams. A worker reconstructs its batch's stream from both the root and the batch index using `SeedSequence(entropy=root_seed, spawn_key=(batch_index,))`. A retry of batch 2 therefore repeats batch 2's draws even on another worker. Starting every batch directly from seed 42 would repeat the same sequence and overstate how many independent samples the campaign contains. Replay assumes the same parameters, batch count and NumPy environment.

The live result was 372 transmitted and 631 absorbed. The transmission fraction was 372/1,003 = 37.09%. For this 2 cm slab with mu = 0.5 per cm, Beer-Lambert predicts 36.79%. The difference was about 0.20 theoretical standard errors. In a smaller example, if one batch transmits 3 of 3 and another 0 of 2, pooling gives 3/5 = 60%. Averaging their percentages gives 50% because that calculation gives unequal-sized batches equal weight.

### Code walkthrough

- `app/compute.py` validates the two batch seed fields, creates the child stream and returns its replay information. `attenuation_statistics` gives individual jobs and campaigns the same formulas.
- `app/campaigns.py` implements integer splitting in `split_photons`. In `summarize_batches`, every job contributes to progress and status, and each completed job contributes its transmitted and absorbed counts. Before any batch finishes, the sampled fraction, standard error and z-score are null. The analytic prediction already exists.
- `app/schemas.py` checks the campaign request. `app/routers/campaigns.py` writes the campaign and jobs in one PostgreSQL transaction, then queues the committed IDs in Redis. Its GET route retrieves a progress snapshot and optionally individual job IDs. `app/main.py` registers the routes ahead of the static UI.
- `tests/test_monte_carlo.py` compares actual draws with NumPy's spawned children. `tests/test_campaigns.py` covers exact splits, unequal weights and partial results. `tests/test_campaign_api.py` executes workers in opposite orders, compares their totals, and exercises rollback, enqueue failure and HTTP validation.
- `README.md` documents the endpoints and a runnable request. `PROGRESS.md` records Phase 2 progress, and this devlog preserves the observed responses.

### How to verify it yourself

From the repository with a migrated test database configured, run the campaign tests. With the updated Compose API running on its default port, the next two commands submit the recorded example and read its current progress. Repeat the GET until the campaign completes.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_monte_carlo.py tests/test_campaigns.py tests/test_campaign_api.py
$campaign = Invoke-RestMethod -Method Post -Uri http://localhost:8000/campaigns -ContentType application/json -Body '{"total_photons":1003,"n_batches":4,"root_seed":42,"params":{"thickness":2,"mu":0.5}}'
Invoke-RestMethod -Uri "http://localhost:8000/campaigns/$($campaign.id)?include_jobs=true" | ConvertTo-Json -Depth 5
```

### Gotchas

A failed job makes the campaign status failed. Counts from successful jobs remain available with `partial: true`. The denominator is the number of photons those completed jobs actually processed. The live run demonstrated distributed execution. Measuring speedup requires timing the same work at multiple worker counts.

### Interview questions

- **Why assign a stream to a batch?** A batch has a stable index across retries and worker schedules, so its samples can be replayed.
- **How did you verify scheduling independence?** The integration test processed two identically configured campaigns in opposite orders. Their aggregates matched each other and their stored job counts.
- **What happens if the fourth job insert fails?** The PostgreSQL transaction rolls back the campaign and the preceding inserts. Enqueueing starts only after commit.
- **What happens if the fourth Redis push fails?** The rows are committed and earlier pushes can already have succeeded. The error includes the campaign ID for inspection. Repeating the POST creates a new campaign.

**Check your understanding**

1. If a different worker retries batch 2, which two values let it reconstruct the same random stream?
   The campaign root seed (42 here) and the zero-based batch index (2) identify the child stream. With the same generator, any worker can replay it.
2. If only the 250-photon batch has finished and 90 photons crossed, what transmission fraction should the partial result report?
   The observed fraction is 90/250 = 0.36, or 36%. Progress is 1 of 4 batches and `partial` is true.

## Measured results

The closing run migrated a fresh PostgreSQL database to `0002_campaigns` and found no schema drift. All 174 tests passed in 2.96 seconds with the two existing dependency deprecation warnings.

Using two worker containers and a fresh PostgreSQL volume at migration head, submitted the README example (1,003 photons, four batches, root seed 42, thickness 2 cm, mu 0.5 per cm). The actual POST and final GET responses were:

```jsonl
{"id":1,"root_seed":42,"n_batches":4}
{"id":1,"name":null,"job_type":"monte_carlo_attenuation","params":{"mu":0.5,"thickness":2.0},"total_photons":1003,"n_batches":4,"root_seed":42,"status":"completed","progress":{"completed":4,"total":4},"partial":false,"aggregate":{"transmitted":372,"absorbed":631,"transmission_fraction":0.3708873379860419,"std_error":0.015252279319313763,"analytic_transmission":0.36787944117144233,"z_score":0.19754256271028825},"jobs":[{"id":1,"status":"completed","batch_index":0},{"id":2,"status":"completed","batch_index":1},{"id":3,"status":"completed","batch_index":2},{"id":4,"status":"completed","batch_index":3}]}
```

The PostgreSQL integration test processed one campaign's jobs in ascending order and its replay in descending order. Both aggregates matched exactly and both agreed with the summed stored results. Database rollback and partial Redis publication were also exercised.
## Problems & decisions

Campaigns accept unsigned 64-bit root seeds. Standalone jobs retain their existing seed behavior. A failed batch takes precedence in campaign status, while only completed batches contribute photons. Redis publication follows database commit. If publication stops midway, the error includes the committed campaign ID. A client retry creates a separate campaign.
## Carry-over
All Day 4 and Phase 2 acceptance criteria are complete. Day 5 begins the worker-scaling benchmark harness.

## Ideas for later
None recorded.

## Glossary

- **Campaign** — a simulation request whose work is distributed across batch jobs.
- **Batch index** — a job's stable position in the campaign split, starting at zero.
- **Child stream** — a reproducible random sequence derived from the campaign root seed and batch index.
- **Partial aggregate** — statistics calculated from the batches that have completed successfully so far.
