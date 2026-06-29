from __future__ import annotations

from fastapi import APIRouter

from app.core.config import settings
from app.pipeline.llm import check_vllm_health
from app.schemas.api import HealthResponse


router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    vllm_ready = await check_vllm_health()

    return HealthResponse(
        status="ok" if vllm_ready else "degraded",
        app=settings.app_name,
        version=settings.app_version,
        ocr={
            "configured": True,
            "language": settings.ocr_language,
        },
        vllm={
            "ready": vllm_ready,
            "base_url": settings.vllm_base_url,
            "model": settings.vllm_model_name,
        },
    )
