"""Cost guard lưu tổng chi phí hằng ngày trong Redis."""

from datetime import datetime, timezone

import redis
from fastapi import HTTPException

from app.config import settings
from app.redis_client import r


PRICE_INPUT_PER_1K = 0.00015
PRICE_OUTPUT_PER_1K = 0.0006


def _budget_key() -> str:
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return f"agent:cost:{day}"


def check_budget() -> None:
    """Chặn request mới khi ngân sách ngày đã hết."""
    try:
        current_cost = float(r.get(_budget_key()) or 0.0)
    except redis.RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Cost storage unavailable.",
        ) from exc

    if current_cost >= settings.daily_budget_usd:
        raise HTTPException(
            status_code=402,
            detail="Daily LLM budget exhausted.",
        )


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Cộng chi phí request vào tổng chi phí hằng ngày."""
    request_cost = (
        input_tokens / 1000 * PRICE_INPUT_PER_1K
        + output_tokens / 1000 * PRICE_OUTPUT_PER_1K
    )

    try:
        pipeline = r.pipeline()
        pipeline.incrbyfloat(_budget_key(), request_cost)
        pipeline.expire(_budget_key(), 172800)
        pipeline.execute()
    except redis.RedisError as exc:
        raise HTTPException(
            status_code=503,
            detail="Cost storage unavailable.",
        ) from exc

    return request_cost