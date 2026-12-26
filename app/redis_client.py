import redis

from app.config import settings

# Must strictly exceed BLPOP_TIMEOUT_SECONDS so idle blocking pops return None
# instead of raising redis.exceptions.TimeoutError.
REDIS_SOCKET_TIMEOUT_SECONDS = 10

redis_client = redis.Redis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    decode_responses=True,
    socket_timeout=REDIS_SOCKET_TIMEOUT_SECONDS,
)
