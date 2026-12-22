# Day 03 — Database migrations and campaign storage (2026-12-22)

**Phase:** 2 | **Branch:** `main` | **Status:** Planned

## Plan

Give each database a reproducible upgrade path from the current jobs table to a schema that supports campaigns and preserves existing jobs.

### Layers and planned commits

1. **Baseline migration** — Add Alembic to `requirements.txt`, configure `alembic.ini`, `alembic/env.py` and `alembic/script.py.mako`, and create `alembic/versions/0001_jobs_baseline.py`. Read the database URL from the existing settings. Compare a freshly migrated database against the existing SQLAlchemy metadata, including identity generation, JSONB columns, timestamp types and server defaults. Planned commit: `build(db): add Alembic with jobs baseline migration`.
2. **Campaign storage** — Update `app/models.py` and create `alembic/versions/0002_campaigns.py`. Store campaign ID, optional name, job type, JSON parameters, total photons, batch count, root seed and creation time. Add a nullable, indexed foreign key from jobs to campaigns. Cover independent jobs, linked jobs, invalid references and root-seed round trips in `tests/test_campaign_schema.py`. Choose a seed representation that can store the full unsigned 64-bit generated seed range. Planned commit: `feat(db): add campaigns and optional job association`.
3. **Startup and CI** — Update `Dockerfile` to include migration files, and `docker-compose.yml` to run a one-shot migration after PostgreSQL is healthy and before the API or worker starts. Replace startup table creation in `app/main.py` and the schema setup in `.github/workflows/ci.yml`. Planned commit: `build(db): run migrations before services and tests`.
4. **Usage and evidence** — Update local and Docker setup in `README.md`. Record commands and observed migration revisions, data-preservation checks and test counts in this devlog and `PROGRESS.md`. Planned commit: `docs(db): document migration setup and existing database adoption`.

### Acceptance criteria

- [ ] On a fresh PostgreSQL database, upgrade through both revisions. Confirm that Alembic reports head and its schema comparison finds no drift.
- [ ] On a disposable copy of a pre-Alembic jobs database, verify the schema matches the baseline before stamping that revision. Upgrade and confirm an existing standalone job retains its ID, input, status and result with a null campaign ID.
- [ ] Exercise downgrade to baseline and re-upgrade on a disposable database. Verify the jobs table survives and the campaign table, foreign key and index disappear and return as expected.
- [ ] Bring up a fresh, isolated Compose stack and verify the migration finishes before the API and worker start. Exercise a standalone job after migration.
- [ ] Run focused and full tests for each layer, starting from 147 passing tests. Commit and push directly to main and verify GitHub Actions.

### Concepts

- A baseline revision describes the schema already in use.
- Stamping records a revision for an existing matching schema. Upgrading executes the migration.
- A nullable foreign key allows a job to run independently or belong to one campaign.
- An index on the campaign ID supports looking up the jobs in a campaign.

### Risks and first checks

Inspect the live jobs schema and current revision before adopting an existing database. A blind stamp can hide schema drift. Use disposable PostgreSQL databases for rollback tests because reverting the campaign revision removes campaign data. Check that both the API and worker wait for migrations. Campaign splitting, seed derivation and HTTP endpoints are scheduled for Day 4.

## Done
## Commits
## Explanation
## Measured results
## Problems & decisions
## Carry-over
## Ideas for later
