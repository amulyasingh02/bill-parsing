from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from app.core.security import require_api_key


Authenticated = Annotated[None, Depends(require_api_key)]


def get_request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", ""))
