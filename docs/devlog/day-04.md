# Day 04 — Reproducible Monte Carlo campaigns (2026-12-23)

**Phase:** 2 | **Branch:** `main` | **Status:** Planned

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

- [ ] Split 1,003 photons across four batches as 251, 251, 251 and 250. Assign the remainder to the earliest batch indices. Enforce positive sizes, at most 1,000 batches and the existing 50-million-photon limit per job.
- [ ] Use `SeedSequence(entropy=root_seed, spawn_key=(batch_index,))`. Verify distinct child streams and equivalence to `SeedSequence(root_seed).spawn(K)[i]`. Reject ambiguous or incomplete seed inputs. Preserve the existing standalone result contract.
- [ ] POST returns HTTP 201 with the campaign ID and a replayable root seed. Store the campaign and all jobs in one database transaction. Test that validation returns 422 without side effects, a database failure leaves no partial campaign, and enqueueing starts only after commit.
- [ ] GET returns 404 for an unknown ID. Report completed/total progress and a status derived from the batch rows. Any failed batch takes precedence. All completed means completed, all queued means queued, and other active combinations mean running.
- [ ] Mark incomplete results partial. Until the first completion, return zero counts and leave sample-dependent statistics undefined. Thereafter sum transmitted and absorbed photons from completed batches, then compute transmission fraction, observed standard error, analytic transmission and z-score. Check a case with unequal batch sizes and a failed batch.
- [ ] Process two campaigns with identical parameters, batch count and root seed in opposite orders. Compare scientific totals, check them against the individual jobs, and exercise the transparent-slab edge case.
- [ ] Use a migrated test database, run focused and full suites for each layer, and verify a complete campaign through Compose. Record actual responses and counts. Commit and push directly to main and verify CI.

### Concepts

- A batch index gives each job a stable random stream across scheduling and retries.
- Summed counts weight each photon equally when batch sizes differ.
- A partial aggregate uses the number of photons in completed batches as its denominator.
- A database transaction keeps campaign and job creation together. Redis publication happens afterward.

### Risks and first checks

The Day 3 schema already supplies the indexed campaign foreign key. Confirm the test database is at `0002_campaigns`. Convert the stored decimal root seed to an exact Python integer before building job JSON. Register the new router before the static root mount. Document the existing failure window if Redis becomes unavailable after commit, including the possibility that only some IDs reached the queue.

## Done
## Commits
## Explanation
## Measured results
## Problems & decisions
## Carry-over
## Ideas for later
