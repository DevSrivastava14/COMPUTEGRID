from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from redis.exceptions import RedisError
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.main import app
from app.models import Campaign, Job
from app.worker import process_job


@pytest.fixture
def api():
    with TestClient(app) as client:
        yield client


def row_counts():
    with SessionLocal() as db:
        return tuple(db.scalar(select(func.count()).select_from(model)) for model in (Campaign, Job))


@pytest.mark.parametrize("changes", [
    {"total_photons": 0}, {"n_batches": 1001}, {"total_photons": 1, "n_batches": 2},
    {"root_seed": 2**64}, {"params": {"mu": -1}}, {"params": {"seed": 1}}, {"n_batches": True},
])
def test_rejects_invalid_campaign(api, mock_redis, changes):
    before = row_counts()
    payload = {"total_photons": 1003, "n_batches": 4, **changes}
    assert api.post("/campaigns", json=payload).status_code == 422
    assert row_counts() == before
    mock_redis.rpush.assert_not_called()


def test_worker_order_and_committed_queue_entries(api, mock_redis):
    def check_visible(queue, job_id):
        with SessionLocal() as db:
            job = db.get(Job, int(job_id))
            assert job is not None
            assert db.scalar(select(func.count()).select_from(Job).where(Job.campaign_id == job.campaign_id)) == 4

    mock_redis.rpush.side_effect = check_visible
    payload = {"total_photons": 1003, "n_batches": 4, "params": {"mu": 0.5, "thickness": 2}}
    aggregates = []
    for reverse in (False, True):
        response = api.post("/campaigns", json=payload)
        assert response.status_code == 201
        created = response.json()
        payload["root_seed"] = created["root_seed"]
        url = f"/campaigns/{created['id']}"
        initial = api.get(url, params={"include_jobs": True}).json()
        assert initial["status"] == "queued" and initial["aggregate"]["transmission_fraction"] is None
        jobs = initial["jobs"][::-1] if reverse else initial["jobs"]
        for i, job in enumerate(jobs):
            process_job(job["id"])
            if i == 0:
                partial = api.get(url).json()
                assert partial["partial"] and partial["status"] == "running"
                assert partial["progress"] == {"completed": 1, "total": 4}
        final = api.get(url).json()
        assert final["status"] == "completed" and not final["partial"]
        assert "jobs" not in final
        with SessionLocal() as db:
            counts = [db.get(Job, job["id"]).result for job in jobs]
        for field in ("transmitted", "absorbed"):
            assert final["aggregate"][field] == sum(batch[field] for batch in counts)
        assert sum(batch["n_photons"] for batch in counts) == 1003
        aggregates.append(final["aggregate"])
    assert aggregates[0] == aggregates[1]
    assert mock_redis.rpush.call_count == 8


def test_failed_batch_and_missing_campaign(api, mock_redis):
    assert api.get("/campaigns/-1").status_code == 404
    assert api.get("/campaigns/9223372036854775807").status_code == 404
    data = {"total_photons": 5, "n_batches": 2, "params": {"mu": 0}, "root_seed": 2**64-1}
    created = api.post("/campaigns", json=data).json()
    url = f"/campaigns/{created['id']}"
    first, second = api.get(url + "?include_jobs=true").json()["jobs"]
    process_job(first["id"])
    with SessionLocal.begin() as db:
        db.get(Job, second["id"]).status = "failed"
    result = api.get(url).json()
    assert result["partial"] and result["status"] == "failed"
    assert result["aggregate"]["transmitted"] == 3
    assert result["aggregate"]["z_score"] == 0
    assert result["root_seed"] == 2**64-1


def test_batch_insert_failure_rolls_back(api, mock_redis):
    def invalidate_job(session, flush_context, instances):
        for obj in session.new:
            if isinstance(obj, Job):
                obj.job_type = None

    before = row_counts()
    event.listen(Session, "before_flush", invalidate_job)
    try:
        with pytest.raises(IntegrityError):
            api.post("/campaigns", json={"total_photons": 2, "n_batches": 2})
    finally:
        event.remove(Session, "before_flush", invalidate_job)
    assert row_counts() == before
    mock_redis.rpush.assert_not_called()


def test_partial_enqueue_reports_committed_campaign(api):
    with patch("app.routers.campaigns.enqueue_job", side_effect=[1, RedisError()]):
        response = api.post("/campaigns", json={"total_photons": 3, "n_batches": 3})
    assert response.status_code == 500
    campaign_id = response.json()["detail"]["campaign_id"]
    assert api.get(f"/campaigns/{campaign_id}").json()["progress"]["total"] == 3
