from __future__ import annotations

from pathlib import Path
import sys
import types
from types import SimpleNamespace

import pytest

pil_module = types.ModuleType("PIL")
pil_image_module = types.ModuleType("PIL.Image")
pil_module.Image = pil_image_module
sys.modules.setdefault("PIL", pil_module)
sys.modules.setdefault("PIL.Image", pil_image_module)
sys.modules.setdefault("fitz", types.ModuleType("fitz"))

from app.core.errors import OcrError  # noqa: E402
from app.pipeline import extractor  # noqa: E402
from app.pipeline.documents import StoredDocument  # noqa: E402
from app.schemas.bill import BillData  # noqa: E402


def stored_document(
    *,
    extension: str = ".jpg",
    path: Path | None = None,
) -> StoredDocument:
    document_path = path or Path("bill.jpg")
    return StoredDocument(
        original_filename=f"bill{extension}",
        safe_filename=f"bill{extension}",
        filename_hash="filename-hash",
        content_hash="content-hash",
        content_type="image/jpeg",
        extension=extension,
        size_bytes=100,
        path=document_path,
        temp_dir=document_path.parent,
    )


def test_prepare_ocr_images_returns_image_path_for_image_document() -> None:
    document = stored_document(path=Path("upload.jpg"))

    assert extractor.prepare_ocr_images(document) == [Path("upload.jpg")]


def test_prepare_ocr_images_renders_pdf_pages(monkeypatch) -> None:
    document = stored_document(extension=".pdf", path=Path("upload.pdf"))
    rendered_pages = [
        SimpleNamespace(image_path=Path("page-1.png")),
        SimpleNamespace(image_path=Path("page-2.png")),
    ]
    monkeypatch.setattr(extractor, "render_document_pdf", lambda document: rendered_pages)

    assert extractor.prepare_ocr_images(document) == [
        Path("page-1.png"),
        Path("page-2.png"),
    ]


def test_prepare_ocr_images_rejects_unknown_document_type() -> None:
    document = stored_document(extension=".txt", path=Path("upload.txt"))

    with pytest.raises(OcrError) as exc_info:
        extractor.prepare_ocr_images(document)

    assert exc_info.value.code == "unsupported_ocr_input"


@pytest.mark.asyncio
async def test_extract_document_orchestrates_ocr_llm_validation(monkeypatch) -> None:
    document = stored_document(path=Path("upload.jpg"))
    seen = {}

    def fake_run_document_ocr(image_paths, *, filename_hash=None):
        seen["image_paths"] = list(image_paths)
        seen["filename_hash"] = filename_hash
        return SimpleNamespace(
            text="Vendor Hotel\nTotal 1000\nGSTIN 27ABCDE1234F1Z5",
            character_count=44,
        )

    async def fake_extract_bill_json(prompt: str, *, filename_hash=None) -> str:
        seen["prompt"] = prompt
        seen["llm_filename_hash"] = filename_hash
        return "{\"vendor_name\":\"Vendor Hotel\",\"total_amount\":1000}"

    monkeypatch.setattr(extractor, "run_document_ocr", fake_run_document_ocr)
    monkeypatch.setattr(extractor, "extract_bill_json", fake_extract_bill_json)
    monkeypatch.setattr(
        extractor,
        "build_bill_extraction_prompt",
        lambda text: f"PROMPT: {text}",
    )
    monkeypatch.setattr(
        extractor,
        "validate_bill_data",
        lambda raw_output, *, filename_hash=None: BillData(
            vendor_name="Vendor Hotel",
            total_amount=1000,
        ),
    )
    monkeypatch.setattr(extractor, "score_bill_confidence", lambda bill: 0.75)
    monkeypatch.setattr(extractor, "elapsed_seconds", lambda start_time: 0.25)

    result = await extractor.extract_document(document)

    assert seen["image_paths"] == [Path("upload.jpg")]
    assert seen["filename_hash"] == "filename-hash"
    assert seen["prompt"].startswith("PROMPT: Vendor Hotel")
    assert seen["llm_filename_hash"] == "filename-hash"
    assert result.data.vendor_name == "Vendor Hotel"
    assert result.confidence_score == 0.75
    assert result.metadata.filename_hash == "filename-hash"
    assert result.metadata.content_hash == "content-hash"
    assert result.metadata.file_type == ".jpg"
    assert result.metadata.page_count == 1
    assert result.metadata.ocr_character_count == 44


@pytest.mark.asyncio
async def test_extract_document_rejects_short_ocr_text(monkeypatch) -> None:
    document = stored_document(path=Path("upload.jpg"))

    monkeypatch.setattr(
        extractor,
        "run_document_ocr",
        lambda image_paths, *, filename_hash=None: SimpleNamespace(
            text="tiny",
            character_count=4,
        ),
    )

    with pytest.raises(OcrError) as exc_info:
        await extractor.extract_document(document)

    assert exc_info.value.code == "insufficient_ocr_text"
