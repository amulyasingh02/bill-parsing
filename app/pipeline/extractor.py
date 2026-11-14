from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from app.core.config import settings
from app.core.errors import OcrError
from app.pipeline.confidence import score_bill_confidence
from app.pipeline.documents import StoredDocument
from app.pipeline.llm import extract_bill_json
from app.pipeline.ocr import OcrResult, extract_text_from_images
from app.pipeline.pdf import render_document_pdf
from app.pipeline.prompts import build_bill_extraction_prompt
from app.pipeline.validation import validate_bill_data
from app.schemas.bill import BillData
from app.utils.timing import current_timer, elapsed_seconds


@dataclass(frozen=True)
class ExtractionMetadata:
    filename_hash: str
    content_hash: str
    file_type: str
    page_count: int
    ocr_character_count: int
    processing_duration_seconds: float
    model_name: str


@dataclass(frozen=True)
class ExtractionResult:
    data: BillData
    confidence_score: float
    metadata: ExtractionMetadata
    validation_warnings: list[str]


async def extract_document(document: StoredDocument) -> ExtractionResult:
    start_time = current_timer()
    image_paths = prepare_ocr_images(document)
    ocr_result = run_document_ocr(
        image_paths,
        filename_hash=document.filename_hash,
    )

    if ocr_result.character_count < settings.min_ocr_text_chars:
        raise OcrError(
            "No usable OCR text extracted from document.",
            code="insufficient_ocr_text",
            filename_hash=document.filename_hash,
        )

    prompt_input = ocr_result if hasattr(ocr_result, "layout_text") else ocr_result.text
    prompt = build_bill_extraction_prompt(prompt_input)
    print("Prompt sent to LLM:", prompt)  #

    raw_llm_output = await extract_bill_json(
        prompt,
        filename_hash=document.filename_hash,
    )
    print("Raw LLM output:", raw_llm_output)  # Debugging line
    bill_data = validate_bill_data(
        raw_llm_output,
        filename_hash=document.filename_hash,
    )
    confidence_score = score_bill_confidence(bill_data)

    return ExtractionResult(
        data=bill_data,
        confidence_score=confidence_score,
        metadata=ExtractionMetadata(
            filename_hash=document.filename_hash,
            content_hash=document.content_hash,
            file_type=document.extension,
            page_count=len(image_paths),
            ocr_character_count=ocr_result.character_count,
            processing_duration_seconds=elapsed_seconds(start_time),
            model_name=settings.vllm_model_name,
        ),
        validation_warnings=bill_data.confidence_notes,
    )


async def extract_documents(
    documents: Iterable[StoredDocument],
) -> list[ExtractionResult]:
    results = []

    for document in documents:
        result = await extract_document(document)
        results.append(result)

    return results


def prepare_ocr_images(document: StoredDocument) -> list[Path]:
    if document.is_pdf:
        rendered_pages = render_document_pdf(document)
        return [page.image_path for page in rendered_pages]

    if document.is_image:
        return [document.path]

    raise OcrError(
        "Unsupported document type for OCR.",
        code="unsupported_ocr_input",
        filename_hash=document.filename_hash,
    )


def run_document_ocr(
    image_paths: Iterable[Path],
    *,
    filename_hash: str | None = None,
) -> OcrResult:
    return extract_text_from_images(
        image_paths,
        filename_hash=filename_hash,
    )
