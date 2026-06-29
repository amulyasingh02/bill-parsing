from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PIL import Image

from app.core.config import settings
from app.core.errors import OcrError


@dataclass(frozen=True)
class OcrPageResult:
    page_number: int
    image_path: Path
    text: str
    line_count: int
    average_confidence: float | None = None


@dataclass(frozen=True)
class OcrResult:
    text: str
    pages: list[OcrPageResult]

    @property
    def character_count(self) -> int:
        return len(self.text)

    @property
    def total_line_count(self) -> int:
        return sum(page.line_count for page in self.pages)


_ocr_engine = None


def get_ocr_engine():
    global _ocr_engine

    if _ocr_engine is None:
        from paddleocr import PaddleOCR

        _ocr_engine = PaddleOCR(
            use_angle_cls=settings.ocr_use_angle_cls,
            lang=settings.ocr_language,
        )

    return _ocr_engine


def normalize_image_for_ocr(
    image_path: Path | str,
    *,
    output_dir: Path | None = None,
) -> Path:
    source_path = Path(image_path)

    if source_path.suffix.lower() != ".jfif":
        return source_path

    target_dir = output_dir or source_path.parent
    target_path = target_dir / f"{source_path.stem}.jpg"

    try:
        with Image.open(source_path) as image:
            image.convert("RGB").save(target_path, format="JPEG")
    except Exception as exc:
        raise OcrError(
            "Failed to normalize image for OCR.",
            code="image_normalization_failed",
        ) from exc

    return target_path


def extract_text_from_image(
    image_path: Path | str,
    *,
    page_number: int = 1,
    filename_hash: str | None = None,
) -> OcrPageResult:
    source_path = normalize_image_for_ocr(image_path)

    if not source_path.exists():
        raise OcrError(
            "Image file does not exist.",
            code="image_not_found",
            filename_hash=filename_hash,
            status_code=404,
        )

    try:
        result = get_ocr_engine().ocr(str(source_path), cls=True)
    except Exception as exc:
        raise OcrError(
            "OCR failed for image.",
            code="ocr_failed",
            filename_hash=filename_hash,
        ) from exc

    lines = []
    confidences = []
    if result:
        for page in result:
            if not page:
                continue

            for item in page:
                try:
                    bbox = item[0]
                    text = item[1][0]
                    confidence = item[1][1]
                    x_coordinate = bbox[0][0]
                    y_coordinate = bbox[0][1]
                    lines.append((y_coordinate, x_coordinate, text))
                    confidences.append(float(confidence))
                except (IndexError, TypeError, ValueError):
                    continue

    lines.sort(key=lambda line: (line[0], line[1]))
    page_text = "\n".join(text for _, _, text in lines).strip()
    average_confidence = None
    if confidences:
        average_confidence = round(sum(confidences) / len(confidences), 4)

    return OcrPageResult(
        page_number=page_number,
        image_path=source_path,
        text=page_text,
        line_count=len(lines),
        average_confidence=average_confidence,
    )


def extract_text_from_images(
    image_paths: Iterable[Path | str],
    *,
    filename_hash: str | None = None,
) -> OcrResult:
    page_results = []

    for page_number, image_path in enumerate(image_paths, start=1):
        page_result = extract_text_from_image(
            image_path,
            page_number=page_number,
            filename_hash=filename_hash,
        )
        page_results.append(page_result)

    full_text = settings.ocr_page_separator.join(
        page.text for page in page_results if page.text
    ).strip()

    return OcrResult(
        text=full_text,
        pages=page_results,
    )
