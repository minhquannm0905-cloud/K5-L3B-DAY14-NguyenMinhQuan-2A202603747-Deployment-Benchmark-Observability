"""Rate limiting dùng Redis sorted set."""

import hashlib
import time
import uuid

import redis
from fastapi import HTTPException

from app.config import settings
from app.redis_client import r


RATE_LIMIT_SCRIPT = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
local member = ARGV[3]
local window_start = now - 60

redis.call("ZREMRANGEBYSCORE", key, "-inf", window_start)
local count = redis.call("ZCARD", key)

if count >= limit then
    local oldest = redis.call("ZRANGE", key, 0, 0, "WITHSCORES")
    local retry_after = 1

    if #oldest >= 2 then
        retry_after = math.max(
            1,
            math.ceil(60 - (now - tonumber(oldest[2])))
        )
    end

    return {0, retry_after}
end

redis.call("ZADD", key, now, member)
redis.call("EXPIRE", key, 60)
return {1, 0}
"""


def check_rate_limit(key: str) -> None:
    """Giới hạn số request trong cửa sổ trượt 60 giây."""
    key_hash = hashlib.sha256(key.encode("utf-8")).hexdigest()
    redis_key = f"rate_limit:{key_hash}"
    now = time.time()
    member = f"{now}:{uuid.uuid4().hex}"

    try:
        allowed, retry_after = r.eval(
            RATE_LIMIT_SCRIPT,
            1,
            redis_key,
            now,
            settings.rate_limit_per_minute,
            member,
        )
    except redis.RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Rate-limit storage unavailable.",
        ) from exc

    if not int(allowed):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded.",
            headers={"Retry-After": str(int(retry_after))},
        )