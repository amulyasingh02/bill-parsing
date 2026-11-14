from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

from PIL import Image

from app.core.config import settings
from app.core.errors import OcrError


@dataclass(frozen=True)
class OcrLine:
    text: str
    confidence: float
    bbox: list[list[float]]
    x: float
    y: float
    w: float
    h: float


@dataclass(frozen=True)
class OcrPageResult:
    page_number: int
    image_path: Path
    text: str
    line_count: int
    average_confidence: float | None = None
    width: int | None = None
    height: int | None = None
    lines: list[OcrLine] = field(default_factory=list)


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

    @property
    def layout_text(self) -> str:
        page_blocks = []
        for page in self.pages:
            page_lines = []
            if page.width is not None and page.height is not None:
                page_lines.append(
                    f"PAGE {page.page_number} size={page.width}x{page.height}"
                )

            line_blocks = [
                (
                    f"[p={page.page_number} y={line.y:.3f} x={line.x:.3f} "
                    f"w={line.w:.3f} h={line.h:.3f} conf={line.confidence:.3f}] "
                    f"{line.text}"
                )
                for line in page.lines
                if line.text.strip()
            ]
            page_lines.extend(line_blocks)
            if page_lines:
                page_blocks.append("\n".join(page_lines))

        return settings.ocr_page_separator.join(page_blocks).strip()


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
        with Image.open(source_path) as image:
            image_width, image_height = image.size
        result = get_ocr_engine().ocr(str(source_path), cls=True)
    except Exception as exc:
        raise OcrError(
            "OCR failed for image.",
            code="ocr_failed",
            filename_hash=filename_hash,
        ) from exc

    lines = []
    ocr_lines = []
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
                    ocr_line = build_ocr_line(
                        text=text,
                        confidence=float(confidence),
                        bbox=bbox,
                        image_width=image_width,
                        image_height=image_height,
                    )
                    lines.append((y_coordinate, x_coordinate, text, ocr_line))
                    ocr_lines.append(ocr_line)
                    confidences.append(float(confidence))
                except (IndexError, TypeError, ValueError):
                    continue

    lines.sort(key=lambda line: (line[0], line[1]))
    ocr_lines = [line for _, _, _, line in lines]
    page_text = "\n".join(text for _, _, text, _ in lines).strip()
    average_confidence = None
    if confidences:
        average_confidence = round(sum(confidences) / len(confidences), 4)

    return OcrPageResult(
        page_number=page_number,
        image_path=source_path,
        text=page_text,
        line_count=len(lines),
        average_confidence=average_confidence,
        width=image_width,
        height=image_height,
        lines=ocr_lines,
    )


def build_ocr_line(
    bbox: list[list[float]],
    text: str,
    confidence: float,
    *,
    page_number: int | None = None,
    image_width: int,
    image_height: int,
) -> OcrLine:
    del page_number

    x_values = [point[0] for point in bbox]
    y_values = [point[1] for point in bbox]
    min_x = min(x_values)
    max_x = max(x_values)
    min_y = min(y_values)
    max_y = max(y_values)

    width = max(image_width, 1)
    height = max(image_height, 1)

    return OcrLine(
        text=text,
        confidence=confidence,
        bbox=bbox,
        x=min_x / width,
        y=min_y / height,
        w=(max_x - min_x) / width,
        h=(max_y - min_y) / height,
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
