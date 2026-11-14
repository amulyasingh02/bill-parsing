from __future__ import annotations

import sys
import types
from pathlib import Path

pil_module = types.ModuleType("PIL")
pil_image_module = types.ModuleType("PIL.Image")
pil_module.Image = pil_image_module
sys.modules.setdefault("PIL", pil_module)
sys.modules.setdefault("PIL.Image", pil_image_module)

from app.pipeline.ocr import OcrPageResult, OcrResult, build_ocr_line  # noqa: E402


def test_build_ocr_line_normalizes_bbox_coordinates() -> None:
    line = build_ocr_line(
        [[100, 50], [300, 50], [300, 90], [100, 90]],
        "PNR No.",
        0.97,
        page_number=1,
        image_width=1000,
        image_height=500,
    )

    assert line.text == "PNR No."
    assert line.confidence == 0.97
    assert line.x == 0.1
    assert line.y == 0.1
    assert line.w == 0.2
    assert line.h == 0.08


def test_ocr_result_layout_text_includes_positioned_lines() -> None:
    line = build_ocr_line(
        [[10, 20], [110, 20], [110, 40], [10, 40]],
        "1234567890",
        0.95,
        page_number=1,
        image_width=200,
        image_height=100,
    )
    page = OcrPageResult(
        page_number=1,
        image_path=Path("page.png"),
        text="1234567890",
        line_count=1,
        lines=[line],
        width=200,
        height=100,
        average_confidence=0.95,
    )

    layout_text = OcrResult(text="1234567890", pages=[page]).layout_text

    assert "PAGE 1 size=200x100" in layout_text
    assert "[p=1 y=0.200 x=0.050" in layout_text
    assert "conf=0.95] 1234567890" in layout_text
