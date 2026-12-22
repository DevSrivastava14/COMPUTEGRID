# Day 03 — Database migrations and campaign storage (2026-12-22)

**Phase:** 2 | **Branch:** `main` | **Status:** In progress

## Plan

Give each database a reproducible upgrade path from the current jobs table to a schema that supports campaigns and preserves existing jobs.

### Layers and planned commits

1. **Baseline migration** — Add Alembic to `requirements.txt`, configure `alembic.ini`, `alembic/env.py` and `alembic/script.py.mako`, and create `alembic/versions/0001_jobs_baseline.py`. Read the database URL from the existing settings. Compare a freshly migrated database against the existing SQLAlchemy metadata, including identity generation, JSONB columns, timestamp types and server defaults. Planned commit: `build(db): add Alembic with jobs baseline migration`.
2. **Campaign storage** — Update `app/models.py` and create `alembic/versions/0002_campaigns.py`. Store campaign ID, optional name, job type, JSON parameters, total photons, batch count, root seed and creation time. Add a nullable, indexed foreign key from jobs to campaigns. Cover independent jobs, linked jobs, invalid references and root-seed round trips in `tests/test_campaign_schema.py`. Choose a seed representation that can store the full unsigned 64-bit generated seed range. Planned commit: `feat(db): add campaigns and optional job association`.
3. **Startup and CI** — Update `Dockerfile` to include migration files, and `docker-compose.yml` to run a one-shot migration after PostgreSQL is healthy and before the API or worker starts. Replace startup table creation in `app/main.py` and the schema setup in `.github/workflows/ci.yml`. Planned commit: `build(db): run migrations before services and tests`.
4. **Usage and evidence** — Update local and Docker setup in `README.md`. Record commands and observed migration revisions, data-preservation checks and test counts in this devlog and `PROGRESS.md`. Planned commit: `docs(db): document migration setup and existing database adoption`.

### Acceptance criteria

- [x] On a fresh PostgreSQL database, upgrade through both revisions. Confirm that Alembic reports head and its schema comparison finds no drift.
- [x] On a disposable copy of a pre-Alembic jobs database, verify the schema matches the baseline before stamping that revision. Upgrade and confirm an existing standalone job retains its ID, input, status and result with a null campaign ID.
- [x] Exercise downgrade to baseline and re-upgrade on a disposable database. Verify the jobs table survives and the campaign table, foreign key and index disappear and return as expected.
- [x] Bring up a fresh, isolated Compose stack and verify the migration finishes before the API and worker start. Exercise a standalone job after migration.
- [x] Run focused and full tests for each layer, starting from 147 passing tests. Commit and push directly to main and verify GitHub Actions.

### Concepts

- A baseline revision describes the schema already in use.
- Stamping records a revision for an existing matching schema. Upgrading executes the migration.
- A nullable foreign key allows a job to run independently or belong to one campaign.
- An index on the campaign ID supports looking up the jobs in a campaign.

### Risks and first checks

Inspect the live jobs schema and current revision before adopting an existing database. A blind stamp can hide schema drift. Use disposable PostgreSQL databases for rollback tests because reverting the campaign revision removes campaign data. Check that both the API and worker wait for migrations. Campaign splitting, seed derivation and HTTP endpoints are scheduled for Day 4.

## Done

Added a frozen jobs baseline and a reversible campaign migration. Both services wait for the migration container. Local setup and CI apply the same revisions. The README includes the one-time adoption procedure for older databases.

## Commits

- `b5b754d` — Alembic configuration and jobs baseline. Fresh upgrade and schema comparison passed, followed by all 147 tests.
- `7a23f27` — Campaigns and the optional foreign key. Both database tests and all 149 tests passed.
- `d25b26b` — Migrated startup and CI. All 60 API/worker tests and all 149 tests passed. [GitHub Actions](https://github.com/DevSrivastava14/COMPUTEGRID/actions/runs/51119496512) passed.

## Explanation
## Measured results

1. Restored a jobs-only PostgreSQL dump into a disposable database. Compared its schema-only dump with a fresh `python -m alembic upgrade 0001_jobs_baseline` database. Column definitions matched by name, including defaults, identity and primary key.
2. Ran `python -m alembic stamp 0001_jobs_baseline` on the matching copy, then `upgrade head`, `downgrade 0001_jobs_baseline` and `upgrade head`. All 344 legacy rows had the same digest over all original columns before and after both upgrades. All 344 campaign IDs were null. Inspected the foreign key and index at head and confirmed their removal on downgrade.
3. On a fresh isolated Compose volume, migration exited successfully before API/worker startup. `python -m alembic current` reported `0002_campaigns (head)` and `python -m alembic check` found no drift. Submitted a standalone 1,000-photon job with seed 42 and default thickness and mu. Job 1 completed, with 377 transmitted, 623 absorbed and a null campaign ID.
4. Final local run: 149 passed with the two existing dependency warnings. The maximum unsigned 64-bit seed round-tripped exactly through PostgreSQL.

## Problems & decisions

The legacy table stored retry_count last. Its column definition matched the baseline. The application accesses fields by name. Campaign root seeds use NUMERIC(20,0) because signed BIGINT cannot represent the upper half of the generated 64-bit range. Adoption and rollback were rehearsed on copies.
## Carry-over
## Ideas for later
