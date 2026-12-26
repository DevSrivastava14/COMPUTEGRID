import logging
from app.redis_client import redis_client

logger = logging.getLogger(__name__)

JOB_QUEUE_KEY = "computegrid:jobs"
BLPOP_TIMEOUT_SECONDS = 5


def enqueue_job(job_id: int) -> int:
    """Enqueue a job ID at the tail of the Redis queue."""
    logger.info("job_id=%d | enqueued to Redis queue '%s'", job_id, JOB_QUEUE_KEY)
    return redis_client.rpush(JOB_QUEUE_KEY, str(job_id))


def dequeue_job() -> int | None:
    """Dequeue a job ID from the head of the Redis queue (FIFO, non-blocking)."""
    item = redis_client.lpop(JOB_QUEUE_KEY)
    if item is not None:
        job_id = int(item)
        logger.info("job_id=%d | dequeued from Redis queue '%s'", job_id, JOB_QUEUE_KEY)
        return job_id
    return None


def dequeue_job_blocking(timeout: int | float = BLPOP_TIMEOUT_SECONDS) -> int | None:
    """Block until a job ID is available at the head of the Redis queue, or return None on timeout."""
    if timeout <= 0:
        raise ValueError("BLPOP timeout must be positive so workers can check for shutdown.")
    item = redis_client.blpop(JOB_QUEUE_KEY, timeout=timeout)
    if item is not None:
        _queue_key, raw_job_id = item
        job_id = int(raw_job_id)
        logger.info("job_id=%d | dequeued (blocking) from Redis queue '%s'", job_id, JOB_QUEUE_KEY)
        return job_id
    return None
