from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz

from app.core.config import settings
from app.core.errors import PdfError
from app.pipeline.documents import StoredDocument


@dataclass(frozen=True)
class RenderedPage:
    page_number: int
    image_path: Path
    width: int
    height: int


def render_document_pdf(
    document: StoredDocument,
    *,
    dpi: int | None = None,
    image_format: str | None = None,
) -> list[RenderedPage]:
    if not document.is_pdf:
        raise PdfError(
            "Only PDF documents can be rendered.",
            code="not_a_pdf",
            filename_hash=document.filename_hash,
        )

    return render_pdf_to_images(
        document.path,
        document.temp_dir,
        filename_hash=document.filename_hash,
        dpi=dpi,
        image_format=image_format,
    )


def render_pdf_to_images(
    pdf_path: Path | str,
    output_dir: Path | str,
    *,
    filename_hash: str | None = None,
    dpi: int | None = None,
    image_format: str | None = None,
) -> list[RenderedPage]:
    source_path = Path(pdf_path)
    target_dir = Path(output_dir)
    render_dpi = dpi or settings.pdf_render_dpi
    render_format = image_format or settings.pdf_image_format

    if not source_path.exists():
        raise PdfError(
            "PDF file does not exist.",
            code="pdf_not_found",
            filename_hash=filename_hash,
            status_code=404,
        )

    if source_path.suffix.lower() != ".pdf":
        raise PdfError(
            "Input file is not a PDF.",
            code="not_a_pdf",
            filename_hash=filename_hash,
        )

    target_dir.mkdir(parents=True, exist_ok=True)

    try:
        with fitz.open(source_path) as pdf_document:
            if pdf_document.page_count == 0:
                raise PdfError(
                    "PDF contains no pages.",
                    code="empty_pdf",
                    filename_hash=filename_hash,
                )

            rendered_pages = []
            for page_index in range(pdf_document.page_count):
                page = pdf_document.load_page(page_index)
                pixmap = page.get_pixmap(dpi=render_dpi)
                image_path = target_dir / (
                    f"{source_path.stem}-page-{page_index + 1}.{render_format}"
                )
                pixmap.save(image_path)

                rendered_pages.append(
                    RenderedPage(
                        page_number=page_index + 1,
                        image_path=image_path,
                        width=pixmap.width,
                        height=pixmap.height,
                    )
                )

            return rendered_pages

    except PdfError:
        raise
    except Exception as exc:
        raise PdfError(
            "Failed to render PDF pages.",
            code="pdf_render_failed",
            filename_hash=filename_hash,
        ) from exc
