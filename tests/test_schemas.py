from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.schemas.api import ExtractBillResponse, ExtractionMetadata
from app.schemas.bill import BillData
from app.schemas.errors import ErrorDetail, ErrorResponse


def test_bill_data_defaults_nested_sections() -> None:
    bill = BillData(vendor_name="Hotel Example", total_amount="1200.50")

    assert bill.vendor_name == "Hotel Example"
    assert bill.travel_details.origin is None
    assert bill.accommodation_details.hotel_name is None
    assert bill.fuel_details.quantity is None
    assert bill.confidence_notes == []


def test_bill_data_ignores_extra_llm_fields() -> None:
    bill = BillData.model_validate(
        {
            "vendor_name": "Fuel Station",
            "total_amount": 800,
            "unexpected_model_note": "ignore me",
        }
    )

    assert bill.vendor_name == "Fuel Station"
    assert "unexpected_model_note" not in bill.model_dump()


def test_error_response_rejects_unknown_error_stage() -> None:
    with pytest.raises(ValidationError):
        ErrorResponse(
            request_id="req-1",
            error=ErrorDetail(
                code="bad",
                message="Bad stage",
                stage="database",
            ),
        )


def test_extract_bill_response_builds_from_pipeline_like_result() -> None:
    result = SimpleNamespace(
        data=BillData(vendor_name="Vendor", total_amount=500),
        confidence_score=0.8,
        metadata=SimpleNamespace(
            filename_hash="filename-hash",
            content_hash="content-hash",
            file_type=".pdf",
            page_count=2,
            ocr_character_count=120,
            processing_duration_seconds=1.25,
            model_name="qwen",
        ),
        validation_warnings=["vendor_gstin has an invalid format"],
    )

    response = ExtractBillResponse.from_pipeline_result(
        request_id="req-1",
        result=result,
    )

    assert response.request_id == "req-1"
    assert response.data.vendor_name == "Vendor"
    assert response.metadata == ExtractionMetadata(
        filename_hash="filename-hash",
        content_hash="content-hash",
        file_type=".pdf",
        page_count=2,
        ocr_character_count=120,
        processing_duration_seconds=1.25,
        model_name="qwen",
    )
    assert response.validation_warnings == ["vendor_gstin has an invalid format"]
