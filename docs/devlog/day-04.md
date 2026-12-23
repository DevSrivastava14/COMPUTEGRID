# Day 04 — Reproducible Monte Carlo campaigns (2026-12-23)

**Phase:** 2 | **Branch:** `main` | **Status:** In progress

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

- `7e26f29` — Batch random streams. 24 focused and 155 full-suite tests passed.
- `e5f30e5` — Photon accounting and partial statistics. 32 focused and 163 full-suite tests passed.
- `3dc0979` — Campaign API and worker integration. 43 focused and 174 full-suite tests passed.
## Explanation
## Measured results

Using two worker containers and a fresh PostgreSQL volume at migration head, submitted the README example (1,003 photons, four batches, root seed 42, thickness 2 cm, mu 0.5 per cm). The actual POST and final GET responses were:

```jsonl
{"id":1,"root_seed":42,"n_batches":4}
{"id":1,"name":null,"job_type":"monte_carlo_attenuation","params":{"mu":0.5,"thickness":2.0},"total_photons":1003,"n_batches":4,"root_seed":42,"status":"completed","progress":{"completed":4,"total":4},"partial":false,"aggregate":{"transmitted":372,"absorbed":631,"transmission_fraction":0.3708873379860419,"std_error":0.015252279319313763,"analytic_transmission":0.36787944117144233,"z_score":0.19754256271028825},"jobs":[{"id":1,"status":"completed","batch_index":0},{"id":2,"status":"completed","batch_index":1},{"id":3,"status":"completed","batch_index":2},{"id":4,"status":"completed","batch_index":3}]}
```

The PostgreSQL integration test processed one campaign's jobs in ascending order and its replay in descending order. Both aggregates matched exactly and both agreed with the summed stored results. Database rollback and partial Redis publication were also exercised.
## Problems & decisions

Campaigns accept unsigned 64-bit root seeds. Standalone jobs retain their existing seed behavior. A failed batch takes precedence in campaign status, while only completed batches contribute photons. Redis publication follows database commit. If publication stops midway, the error includes the committed campaign ID. A client retry creates a separate campaign.
## Carry-over
## Ideas for later
