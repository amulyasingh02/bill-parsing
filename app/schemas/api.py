from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.bill import BillData
from app.schemas.errors import ErrorDetail


class RootResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    version: str
    status: Literal["running"]


class OcrHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    configured: bool
    language: str


class VllmHealth(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ready: bool
    base_url: str
    model: str


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "degraded"]
    app: str
    version: str
    ocr: OcrHealth
    vllm: VllmHealth


class ExtractionMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)

    filename_hash: str = Field(
        ...,
        description="SHA-256 hash of the original filename.",
    )
    content_hash: str = Field(
        ...,
        description="SHA-256 hash of the uploaded file content.",
    )
    file_type: str = Field(
        ...,
        description="Normalized file extension including the leading dot.",
        examples=[".pdf", ".jpg"],
    )
    page_count: int = Field(..., ge=1)
    ocr_character_count: int = Field(..., ge=0)
    processing_duration_seconds: float = Field(..., ge=0)
    model_name: str


class ExtractBillResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    data: BillData
    confidence_score: float = Field(..., ge=0, le=1)
    metadata: ExtractionMetadata
    validation_warnings: list[str] = Field(default_factory=list)

    @classmethod
    def from_pipeline_result(
        cls,
        *,
        request_id: str,
        result,
    ) -> "ExtractBillResponse":
        return cls(
            request_id=request_id,
            data=result.data,
            confidence_score=result.confidence_score,
            metadata=ExtractionMetadata.model_validate(result.metadata),
            validation_warnings=result.validation_warnings,
        )


class BatchItemSuccess(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["success"] = "success"
    filename_hash: str
    result: ExtractBillResponse


class BatchItemError(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["error"] = "error"
    filename_hash: str | None = None
    error: ErrorDetail


class ExtractBatchResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    request_id: str
    results: list[BatchItemSuccess | BatchItemError]
