from __future__ import annotations

import json
from types import SimpleNamespace

from app.core.config import settings
from app.pipeline.prompts import (
    build_bill_extraction_prompt,
    build_bill_json_schema_prompt,
)
from app.schemas.bill import BillData


def test_bill_json_schema_prompt_is_built_from_bill_data_schema() -> None:
    assert json.loads(build_bill_json_schema_prompt()) == BillData().model_dump(
        mode="json"
    )


def test_prompt_includes_plain_and_positioned_ocr_text(monkeypatch) -> None:
    monkeypatch.setattr(settings, "prompt_containn_layout_text", True)

    prompt = build_bill_extraction_prompt(
        SimpleNamespace(
            text="Plain line\nPNR No.",
            layout_text="[p=1 y=0.100 x=0.200 w=0.100 h=0.020 conf=0.97] 1234567890",
        )
    )

    assert "Plain OCR text:" in prompt
    assert "Plain line" in prompt
    assert "Positioned OCR text:" in prompt
    assert "[p=1 y=0.100 x=0.200" in prompt
    assert '"travel_details": {' in prompt
    assert '"pnr_number": null' in prompt
