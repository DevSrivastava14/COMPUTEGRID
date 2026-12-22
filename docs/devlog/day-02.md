# Day 02 — Submit and run photon attenuation jobs (2026-12-22)

**Phase:** 1 | **Branch:** `feat/phase-1-mc-workload` | **Status:** Closed

## Plan

### Goal

Submit a seeded attenuation job through the existing jobs API, retrieve its completed result and reject invalid parameters before they reach PostgreSQL or Redis.

### Layers and planned commits

| Order | Files | Work | Commit preview |
|---|---|---|---|
| 1 | `app/compute.py`, `tests/test_monte_carlo.py` | Extract the existing parameter checks for reuse at submission and execution. Keep seed generation and simulation in the execution path. Verify the Day 1 behavior. | `refactor(compute): share attenuation parameter validation` |
| 2 | `app/compute.py`, `tests/test_compute.py` | Register the fourth workload, extend the exact registry assertion and dispatch a fixed-seed example. | `feat(compute): register photon attenuation workload` |
| 3 | `tests/test_worker.py` | Create a queued job, call the existing `process_job`, then reload the row in a fresh session to check completion and its stored result. | `test(worker): verify attenuation job completion` |
| 4 | `app/schemas.py`, `tests/test_api.py` | Apply the shared checks to attenuation requests in `JobCreate`. Test valid, omitted and invalid inputs through `POST /jobs`. | `feat(api): validate attenuation jobs at submission` |
| 5 | `README.md`, `docs/devlog/day-02.md`, `PROGRESS.md` | Update the workload count and table. Run Docker Compose, submit with curl and record the actual submission and completion responses. | `docs(workloads): document and verify attenuation submissions` |

### Acceptance criteria

- [x] A valid POST returns 201 and queues the job ID once. Omitting the parameters accepts the Day 1 defaults.
- [x] Invalid counts, thickness, mu and seeds return 422, including values outside the core's representable range. Verify zero new job rows and zero Redis pushes for rejected requests.
- [x] The worker persists all 12 result fields. For the Day 1 example (1,000 photons, thickness 2 cm, mu 0.5 per cm, seed 42), verify 377 transmitted and 623 absorbed in the same NumPy environment.
- [x] Run focused tests and the full suite at each layer. Use the 135 passing tests at Day 1 close as the starting point and record actual Day 2 counts. Track remote CI separately when a run is available.
- [x] Run `docker compose up --build -d`, POST to `/jobs`, poll `GET /jobs/{id}` until completion and record the commands and responses. The README describes the inputs, defaults and results.

### Concepts

- Dispatch maps a submitted job type to the compute function the worker calls.
- Submission validation prevents retries for a request that can never succeed.
- A fresh database session verifies what the worker actually persisted.
- A seeded example lets us compare the direct function, worker and HTTP paths.

### Risks and first checks

- `JobCreate` currently accepts a generic dictionary. Scope the new checks to attenuation so existing job types, including the tested `ping` submission, keep their behavior.
- The route in `app/routers/jobs.py` commits the row before enqueueing. Validate before the route starts. Preserve the strict four-name registry assertion and the existing retry tests.
- Confirm local PostgreSQL and Docker Desktop availability before the build. The live Compose check exercises real Redis as well as a separate worker process.

## Done

Shared the compute validation rules, registered the workload and exercised the existing worker against PostgreSQL. Submission tests cover omitted inputs and invalid requests before any insert or queue push. Added the fourth workload to the README.

## Commits

- `ac0b05e` shared validation (18 focused, 135 full).
- `3c3d5ad` dispatch registration (39 focused, 136 full).
- `528eb37` worker result persistence (28 focused, 137 full).
- `8ba150a` submission validation (32 focused, 147 full).
- `44e1210` workload documentation and live verification (60 focused, 147 full).
- Local tag `day-02` identifies the closing commit.
## Explanation
### Big picture

Think of submitting a lab sample and getting a tracking number. You can leave after the sample is accepted and use the number to retrieve the measurement later. ComputeGrid now works this way for the Day 1 photon simulation. This is a first step toward running reproducible scientific campaigns across workers.

### Concepts

Job 48 used 1,000 photons, a 2 cm slab, mu of 0.5 per cm and seed 42. Redis carried its ID. PostgreSQL held the inputs, status and eventual result. A worker claimed the queued row, selected the simulation by its job type and committed the result. The final GET returned 377 transmitted and 623 absorbed. Their sum accounts for all 1,000 photons, and the fraction 377/1,000 matches the direct Python run.

### Code walkthrough

- In `app/compute.py`, `validate_attenuation_parameters` checks the inputs and supplies defaults. Both the API and simulation call it, so the accepted ranges stay consistent. A missing seed is generated when the simulation runs. Adding the function to `DISPATCH_TABLE` lets the existing `dispatch_job` select it by name.
- In `app/schemas.py`, `JobCreate.validate_workload` runs after Pydantic reads the request fields and before the route creates the job. A negative photon count therefore produces HTTP 422 immediately. Retrying those same inputs would always fail.
- The existing `create_job` route commits a queued row, pushes its ID to Redis and returns HTTP 201. In the worker, `claim_job` changes the row to running only if its current status is queued. `process_job` loads the inputs, calls dispatch and commits the result and completed status together.
- `tests/test_compute.py` checks registration and seeded dispatch. `tests/test_api.py` checks acceptance, defaults and rejection, including database row counts and calls to Redis. `tests/test_worker.py` reloads the completed job in a fresh SQLAlchemy session to verify all 12 fields reached PostgreSQL.
- The workload table in `README.md` lists inputs, defaults and outputs. `PROGRESS.md` tracks completion. This devlog preserves the actual HTTP responses under Measured results.

### How to verify it yourself

From the repository directory with the local test database and Compose stack available:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_compute.py tests/test_api.py tests/test_worker.py -k attenuation
curl.exe -fsS http://localhost:8000/jobs/48
'{"job_type":"monte_carlo_attenuation","input_data":{"n_photons":0}}' | curl.exe -i -H 'Content-Type: application/json' --data-binary '@-' http://localhost:8000/jobs
```

The GET reads the original job if its database volume is still present. The invalid POST should show HTTP 422. The commands under Measured results submit a fresh valid example.

### Gotchas

HTTP 201 acknowledges creation. The result becomes available when the worker commits completion. The reported simulation runtime covers only the function call. End-to-end timing also includes queue wait and database operations. Agreement for this one seed verifies replay through the stack. Day 1's statistical tests address agreement with the physical model.

### Interview questions I can now answer

- **Why share validation?** One function defines what the API accepts and what a worker can execute, including defaults and numerical edge cases.
- **Why put only an ID in Redis?** Workers can retrieve inputs and current status from the authoritative PostgreSQL row.
- **How did you verify persistence?** A worker test read the result using a new database session. A separate live Compose run retrieved the same counts through HTTP.
- **What failure window remains?** The database commit and the Redis push are separate operations. If enqueueing fails after the commit, a queued row can lack its Redis entry.

**Check your understanding**

1. What does HTTP 201 tell the client? Job 48 was created and its ID is available. Poll `GET /jobs/48` until the status is `completed`, then read `result`. If it reaches `failed`, inspect `error_message`.
2. If two workers receive ID 48, which database condition determines who gets to execute it? Both attempt an atomic update with `WHERE id = 48 AND status = 'queued'`. The worker that changes one row to `running` executes it. The other updates zero rows and skips it.
## Measured results

Closing run on Windows with local PostgreSQL: 147 tests passed in 2.75 seconds. The two existing dependency deprecation warnings came from Starlette TestClient and AnyIO BlockingPortal.

Live PowerShell commands from the repository directory:

```powershell
docker compose up --build -d
$payload = '{"job_type":"monte_carlo_attenuation","input_data":{"n_photons":1000,"thickness":2,"mu":0.5,"seed":42}}'
$created = $payload | curl.exe -fsS -H 'Content-Type: application/json' --data-binary '@-' http://localhost:8000/jobs
if ($LASTEXITCODE) {exit 1}
$created
$id = ($created | ConvertFrom-Json).id
for ($attempt=0; $attempt -lt 30; $attempt++) {
    $readback = curl.exe -fsS "http://localhost:8000/jobs/$id"
    if ($LASTEXITCODE) {exit 1}
    $job = $readback | ConvertFrom-Json
    if ($job.status -in 'completed','failed') {break}
    Start-Sleep -Seconds 1
}
$readback
if ($job.status -ne 'completed' -or $job.result.transmitted -ne 377 -or $job.result.absorbed -ne 623) {exit 1}
```

Submission and final poll responses, in order:

```jsonl
{"job_type":"monte_carlo_attenuation","input_data":{"mu":0.5,"seed":42,"n_photons":1000,"thickness":2},"id":48,"status":"queued","result":null,"error_message":null,"created_at":"2026-12-22T16:48:54.220305Z","started_at":null,"completed_at":null}
{"job_type":"monte_carlo_attenuation","input_data":{"mu":0.5,"seed":42,"n_photons":1000,"thickness":2},"id":48,"status":"completed","result":{"mu":0.5,"seed":42,"z_score":0.5980930174650387,"absorbed":623,"n_photons":1000,"std_error":0.01532550162311172,"thickness":2.0,"transmitted":377,"mean_free_path":2.0,"runtime_seconds":0.007277508000001376,"analytic_transmission":0.36787944117144233,"transmission_fraction":0.377},"error_message":null,"created_at":"2026-12-22T16:48:54.220305Z","started_at":"2026-12-22T16:48:55.127577Z","completed_at":"2026-12-22T16:48:55.213717Z"}
```

## Problems & decisions

Started Docker Desktop after the first Compose command reported an offline Linux engine. The existing worker and API route handled the new workload through dispatch and request-schema validation. Remote CI verification is pending.
## Carry-over

Confirm Phase 1 in remote CI when the branch has a workflow run. Day 3 begins the Alembic baseline and campaign schema.

## Ideas for later

None recorded.

## Glossary

- **Dispatch** selects a compute function using the job type.
- **Atomic claim** grants a worker ownership through one conditional database update.
- **Persistence** means a separate session can retrieve the committed result.
- **Seed** fixes the random stream so the scientific calculation can be replayed in the same environment.
