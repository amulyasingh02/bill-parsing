from __future__ import annotations

import secrets

from fastapi import Header

from app.core.config import settings
from app.core.errors import AppError


async def require_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> None:
    if settings.api_key is None:
        return

    if x_api_key is None or not secrets.compare_digest(x_api_key, settings.api_key):
        raise AppError(
            "Missing or invalid API key.",
            code="invalid_api_key",
            stage="upload",
            status_code=401,
        )
