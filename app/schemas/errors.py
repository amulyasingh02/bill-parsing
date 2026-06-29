from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ErrorStage = Literal["upload", "ocr", "llm", "validation", "system"]


class ErrorDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(
        ...,
        description="Stable machine-readable error code.",
        examples=["unsupported_file_type"],
    )
    message: str = Field(
        ...,
        description="Human-readable summary of what went wrong.",
        examples=["Unsupported file extension: txt."],
    )
    stage: ErrorStage = Field(
        default="system",
        description="Pipeline stage where the error occurred.",
    )
    filename_hash: str | None = Field(
        default=None,
        description="SHA-256 hash of the original filename when available.",
    )


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str | None = Field(
        default=None,
        description="Request identifier returned in the X-Request-ID header.",
    )
    error: ErrorDetail
