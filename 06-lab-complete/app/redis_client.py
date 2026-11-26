"""Kết nối Redis dùng chung cho rate limiter và cost guard."""

import redis

from app.config import settings


r = redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_connect_timeout=1,
    socket_timeout=1,
)


def redis_healthy() -> bool:
    """Trả về True khi Redis sẵn sàng, False nếu mất kết nối."""
    try:
        return bool(r.ping())
    except redis.RedisError:
        return False