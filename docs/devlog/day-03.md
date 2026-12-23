# Day 03 — Database migrations and campaign storage (2026-12-22)

**Phase:** 2 | **Branch:** `main` | **Status:** Closed on 2026-12-23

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

- `37015d0` — Day 3 plan.

- `b5b754d` — Alembic configuration and jobs baseline. Fresh upgrade and schema comparison passed, followed by all 147 tests.
- `7a23f27` — Campaigns and the optional foreign key. Both database tests and all 149 tests passed.
- `d25b26b` — Migrated startup and CI. All 60 API/worker tests and all 149 tests passed. [GitHub Actions](https://github.com/DevSrivastava14/COMPUTEGRID/actions/runs/51119496512) passed.

- `295cb35` — Migration documentation and adoption evidence.
- `cd8328b` — Day 3 walkthrough.
- Tag `day-03` identifies the closing commit.

## Explanation

### Big picture

Think of a lab logbook that has years of individual measurements. The lab starts grouping new measurements by experiment. Adding an optional experiment number lets old records keep their meaning. ComputeGrid now does this with jobs and campaigns. Each job remains a unit a worker can claim. A campaign describes a larger simulation that can span many jobs.

### Concepts and worked example

Suppose a researcher requests 1,000 photons in four equal batches. One campaign can record the material parameters, the total of 1,000, the batch count of four and the root seed. Each of the four future 250-photon jobs can carry the same campaign ID. A foreign key makes PostgreSQL reject an ID that refers to a missing campaign. An index on that column helps find a campaign's jobs. A standalone job leaves the column null. Day 4 will implement splitting, deriving a distinct random stream per batch, and aggregating counts across completed jobs.

### Code walkthrough

- `requirements.txt` supplies Alembic. `alembic.ini` locates the revision directory, `alembic/env.py` connects using the application's database settings and model metadata, and `alembic/script.py.mako` supplies the template for future revisions.
- `0001_jobs_baseline.py` describes the original jobs table, including its generated primary key and defaults. On an empty database, Alembic executes its upgrade. On a verified existing jobs database, stamping this revision records work the original application already performed. Stamping alone does not inspect the schema.
- In `0002_campaigns.py`, `upgrade()` creates the campaigns table and adds the nullable, indexed foreign key. `downgrade()` removes the index, constraint, column and campaign table in dependency order. It retains job rows but discards campaign records and membership.
- `app/models.py` maps both tables for SQLAlchemy. The campaign root seed uses exact decimal storage with 20 digits and zero fractional digits. The largest unsigned 64-bit seed is 18,446,744,073,709,551,615, which exceeds the signed PostgreSQL BIGINT limit. `tests/test_campaign_schema.py` reloads that value from PostgreSQL, checks both kinds of job and verifies that a missing campaign triggers a foreign-key violation.
- The `Dockerfile` packages the migrations. In `docker-compose.yml`, the migration service waits for PostgreSQL, runs through the latest revision, and exits. Both API and worker require a successful exit. Previously `app/main.py` ran `create_all()` at API startup. That could create missing tables but could leave an existing jobs table without the new column. CI now runs the migration and checks for schema differences before pytest.
- `README.md` documents fresh setup and legacy adoption. `PROGRESS.md` tracks completion, and the measurements below record what happened on the disposable copies.

### How to verify it yourself

From the repository with the project environment activated:

```powershell
python -m alembic history
python -m alembic current
python -m alembic check
```

History lists the revisions shipped in the code. Current reads the revision recorded in the configured database. On a migrated database, expect `0002_campaigns (head)`; check should find no new upgrade operations. The original legacy database still needs the adoption steps in the README.

### Gotchas

An already-correct row count can hide a changed value. In the migration rehearsal we compared every original job field, ordered by ID, across all 344 copied rows. A separate fresh Compose run verified that the API and worker could still complete a standalone job.

### Interview questions

- **Why use migrations for a running platform?** A revision defines the precise change from one schema to the next and gives each database a record of which changes it has applied.
- **Why make campaign membership optional?** Old and new standalone jobs remain valid, and PostgreSQL still enforces every populated reference.
- **What does today's implementation prove?** The platform can store campaigns, preserve existing jobs and start services on the migrated schema. Parallel campaign execution and scaling measurements are later milestones.
- **Can rollback recover a deleted campaign?** Downgrading removes the campaign data. Re-upgrading recreates its structure. Recovering prior campaign records requires a backup.

**Check your understanding**

1. On an old database whose jobs schema matches the baseline, why stamp revision 0001 and then upgrade to 0002?
2. How does PostgreSQL distinguish a valid standalone job from a job that refers to a missing campaign?
## Measured results

1. Restored a jobs-only PostgreSQL dump into a disposable database. Compared its schema-only dump with a fresh `python -m alembic upgrade 0001_jobs_baseline` database. Column definitions matched by name, including defaults, identity and primary key.
2. Ran `python -m alembic stamp 0001_jobs_baseline` on the matching copy, then `upgrade head`, `downgrade 0001_jobs_baseline` and `upgrade head`. All 344 legacy rows had the same digest over all original columns before and after both upgrades. All 344 campaign IDs were null. Inspected the foreign key and index at head and confirmed their removal on downgrade.
3. On a fresh isolated Compose volume, migration exited successfully before API/worker startup. `python -m alembic current` reported `0002_campaigns (head)` and `python -m alembic check` found no drift. Submitted a standalone 1,000-photon job with seed 42 and default thickness and mu. Job 1 completed, with 377 transmitted, 623 absorbed and a null campaign ID.
4. Final local run: 149 passed with the two existing dependency warnings. The maximum unsigned 64-bit seed round-tripped exactly through PostgreSQL.

## Problems & decisions

The closing run on 2026-12-23 migrated a fresh disposable PostgreSQL database to `0002_campaigns`. Alembic found no schema drift. All 149 tests passed in 6.86 seconds with two existing dependency deprecation warnings. The temporary database was removed.

The legacy table stored retry_count last. Its column definition matched the baseline. The application accesses fields by name. Campaign root seeds use NUMERIC(20,0) because signed BIGINT cannot represent the upper half of the generated 64-bit range. Adoption and rollback were rehearsed on copies.
## Carry-over

Apply the documented adoption procedure before using the original pre-Alembic database with the migrated application. Day 4 covers campaign submission, batch seeds and aggregation.

## Ideas for later

None recorded.

## Glossary

- **Revision** — one versioned database change.
- **Head** — the latest revision in this migration history.
- **Stamp** — record a revision as applied without executing its migration.
- **Foreign key** — a database rule requiring a referenced row to exist for a populated key.
- **Root seed** — the starting value from which a campaign can derive repeatable batch random streams.
