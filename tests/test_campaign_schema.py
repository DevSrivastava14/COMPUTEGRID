import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Campaign, Job


def test_campaign_and_standalone_jobs(db_session):
    seed = 2**64 - 1
    campaign = Campaign(job_type="monte_carlo_attenuation", params={"mu": 1},
                        total_photons=100, n_batches=2, root_seed=seed)
    db_session.add(campaign)
    db_session.flush()
    linked = Job(job_type=campaign.job_type, campaign_id=campaign.id)
    standalone = Job(job_type="matrix_stats")
    db_session.add_all([linked, standalone])
    db_session.flush()
    db_session.expire_all()
    assert campaign.root_seed == seed
    assert campaign.name is None and campaign.created_at is not None
    assert linked.campaign_id == campaign.id
    assert standalone.campaign_id is None


def test_unknown_campaign_is_rejected(db_session):
    db_session.add(Job(job_type="matrix_stats", campaign_id=-1))
    with pytest.raises(IntegrityError) as error:
        db_session.flush()
    assert error.value.orig.sqlstate == "23503"
