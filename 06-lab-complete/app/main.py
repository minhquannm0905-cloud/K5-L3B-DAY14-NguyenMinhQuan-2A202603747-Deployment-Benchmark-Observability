"""Production-ready AI agent cho Part 6."""

import json
import logging
import sys
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Depends, FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.auth import verify_api_key
from app.config import settings
from app.cost_guard import check_budget, record_cost
from app.rate_limiter import check_rate_limit
from app.redis_client import r, redis_healthy
from utils.mock_llm import ask as llm_ask


class JsonFormatter(logging.Formatter):
    """Mỗi dòng log ứng dụng là một JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "lvl": record.levelname,
            "event": getattr(record, "event", record.getMessage()),
        }

        for field in (
            "path",
            "status",
            "ms",
            "environment",
            "input_tokens",
            "output_tokens",
            "cost_usd",
        ):
            if hasattr(record, field):
                payload[field] = getattr(record, field)

        return json.dumps(payload, ensure_ascii=False)


logger = logging.getLogger("production_agent")
logger.setLevel(logging.INFO)
logger.handlers.clear()

handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
logger.addHandler(handler)
logger.propagate = False


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Khởi động và dừng ứng dụng an toàn dưới Uvicorn."""
    logger.info(
        "startup",
        extra={
            "event": "startup",
            "environment": settings.environment,
        },
    )

    yield

    logger.info(
        "shutdown",
        extra={
            "event": "shutdown",
            "environment": settings.environment,
        },
    )

    try:
        r.close()
    except Exception:
        pass


app = FastAPI(
    title="Production AI Agent",
    version="1.0.0",
    lifespan=lifespan,
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    user_id: str | None = None


@app.get("/health")
def health():
    """Liveness: process còn chạy thì luôn trả HTTP 200."""
    return {
        "status": "ok",
        "environment": settings.environment,
        "version": app.version,
    }


@app.get("/ready")
def ready():
    """Readiness: Redis phải kết nối được."""
    if not redis_healthy():
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "reason": "redis_unavailable",
            },
        )

    return {
        "status": "ready",
        "redis": "connected",
    }


@app.post("/ask")
def ask(
    body: AskRequest,
    api_key: str = Depends(verify_api_key),
):
    """Endpoint chính có auth, rate limit và cost guard."""
    started = time.perf_counter()

    check_rate_limit(api_key)
    check_budget()

    answer = llm_ask(body.question)

    input_tokens = max(1, len(body.question.split()))
    output_tokens = max(1, len(answer.split()))
    request_cost = record_cost(input_tokens, output_tokens)

    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)

    logger.info(
        "request_completed",
        extra={
            "event": "request_completed",
            "path": "/ask",
            "status": 200,
            "ms": elapsed_ms,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": request_cost,
        },
    )

    return {
        "question": body.question,
        "answer": answer,
        "cost_usd": request_cost,
    }