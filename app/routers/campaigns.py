from fastapi import APIRouter, Depends, HTTPException
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.campaigns import split_photons, summarize_batches
from app.database import get_db
from app.models import Campaign, Job
from app.queue import enqueue_job
from app.schemas import CampaignCreate

router = APIRouter(prefix="/campaigns", tags=["campaigns"])


@router.post("", status_code=201)
def create_campaign(request: CampaignCreate, db: Session = Depends(get_db)):
    params = request.params.model_dump()
    with db.begin():
        campaign = Campaign(**request.model_dump())
        db.add(campaign)
        db.flush()
        campaign_id = campaign.id
        jobs = [
            Job(job_type=request.job_type, campaign_id=campaign_id, input_data={
                **params, "n_photons": size, "root_seed": request.root_seed, "batch_index": index,
            })
            for index, size in enumerate(split_photons(request.total_photons, request.n_batches))
        ]
        db.add_all(jobs)
        db.flush()
        ids = [job.id for job in jobs]

    try:
        for job_id in ids:
            enqueue_job(job_id)
    except RedisError as exc:
        raise HTTPException(status_code=500, detail={
            "message": "Campaign committed but enqueueing did not finish.",
            "campaign_id": campaign_id,
        }) from exc
    return {"id": campaign_id, "root_seed": request.root_seed, "n_batches": len(ids)}


@router.get("/{campaign_id}")
def get_campaign(campaign_id: int, include_jobs: bool = False, db: Session = Depends(get_db)):
    if not 1 <= campaign_id < 2**63:
        raise HTTPException(status_code=404, detail="Campaign not found")
    campaign = db.get(Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail="Campaign not found")
    jobs = db.scalars(select(Job).where(Job.campaign_id == campaign_id).order_by(Job.id)).all()
    summary = summarize_batches(
        ((job.status, job.result) for job in jobs),
        campaign.params["thickness"] * campaign.params["mu"],
    )
    if include_jobs:
        summary["jobs"] = [{"id": job.id, "status": job.status, "batch_index": job.input_data["batch_index"]}
                           for job in jobs]
    return {
        "id": campaign.id, "name": campaign.name, "job_type": campaign.job_type,
        "params": campaign.params, "total_photons": campaign.total_photons,
        "n_batches": campaign.n_batches, "root_seed": int(campaign.root_seed), **summary,
    }
