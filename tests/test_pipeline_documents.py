from __future__ import annotations

from io import BytesIO

import pytest
from fastapi import UploadFile

from app.core.errors import DocumentError
from app.pipeline.documents import (
    cleanup_temp_dir,
    create_request_temp_dir,
    sanitize_filename,
    store_upload_file,
    store_upload_files_individually,
    validate_batch_size,
    validate_file_metadata,
)
from app.utils.hashing import hash_text


def upload_file(
    *,
    filename: str,
    content: bytes = b"file-content",
    content_type: str = "application/pdf",
) -> UploadFile:
    return UploadFile(
        filename=filename,
        file=BytesIO(content),
        headers={"content-type": content_type},
    )


def test_sanitize_filename_removes_paths_and_unsafe_characters() -> None:
    assert sanitize_filename("../Hotel Bill #42.pdf") == "Hotel_Bill_42.pdf"


def test_validate_batch_size_rejects_empty_batch() -> None:
    with pytest.raises(DocumentError) as exc_info:
        validate_batch_size([])

    assert exc_info.value.code == "empty_batch"
    assert exc_info.value.stage == "upload"


def test_validate_batch_size_rejects_too_many_files() -> None:
    files = [upload_file(filename=f"bill-{index}.pdf") for index in range(3)]

    with pytest.raises(DocumentError) as exc_info:
        validate_batch_size(files, max_batch_size=2)

    assert exc_info.value.code == "batch_too_large"


def test_validate_file_metadata_accepts_octet_stream_for_supported_extension() -> None:
    safe_filename, extension, content_type = validate_file_metadata(
        upload_file(
            filename="bill.pdf",
            content_type="application/octet-stream",
        )
    )

    assert safe_filename == "bill.pdf"
    assert extension == ".pdf"
    assert content_type == "application/octet-stream"


def test_validate_file_metadata_rejects_unsupported_extension() -> None:
    with pytest.raises(DocumentError) as exc_info:
        validate_file_metadata(
            upload_file(
                filename="notes.txt",
                content_type="text/plain",
            )
        )

    assert exc_info.value.code == "unsupported_file_type"
    assert exc_info.value.filename_hash == hash_text("notes.txt")


def test_validate_file_metadata_rejects_unsupported_mime_type() -> None:
    with pytest.raises(DocumentError) as exc_info:
        validate_file_metadata(
            upload_file(
                filename="bill.pdf",
                content_type="text/plain",
            )
        )

    assert exc_info.value.code == "unsupported_mime_type"


@pytest.mark.asyncio
async def test_store_upload_file_writes_content_and_rewinds_file() -> None:
    temp_dir = create_request_temp_dir("test")
    uploaded = upload_file(filename="hotel.pdf", content=b"abc123")

    try:
        document = await store_upload_file(uploaded, temp_dir)

        assert document.original_filename == "hotel.pdf"
        assert document.safe_filename == "hotel.pdf"
        assert document.extension == ".pdf"
        assert document.size_bytes == 6
        assert document.path.read_bytes() == b"abc123"
        assert await uploaded.read() == b"abc123"
    finally:
        cleanup_temp_dir(temp_dir)


@pytest.mark.asyncio
async def test_store_upload_file_rejects_oversized_upload_and_removes_partial_file() -> None:
    temp_dir = create_request_temp_dir("oversized")
    uploaded = upload_file(filename="large.pdf", content=b"123456")

    try:
        with pytest.raises(DocumentError) as exc_info:
            await store_upload_file(uploaded, temp_dir, max_size_bytes=5)

        assert exc_info.value.code == "file_too_large"
        assert list(temp_dir.iterdir()) == []
    finally:
        cleanup_temp_dir(temp_dir)


@pytest.mark.asyncio
async def test_store_upload_files_individually_returns_success_and_error_results() -> None:
    uploads = [
        upload_file(filename="good.pdf", content=b"abc"),
        upload_file(filename="bad.txt", content=b"abc", content_type="text/plain"),
    ]
    results = await store_upload_files_individually(uploads, request_id="batch")

    try:
        assert len(results) == 2
        assert results[0].is_success is True
        assert results[0].document is not None
        assert results[0].document.path.read_bytes() == b"abc"
        assert results[0].filename_hash == results[0].document.filename_hash

        assert results[1].is_success is False
        assert results[1].document is None
        assert results[1].error is not None
        assert results[1].error.code == "unsupported_file_type"
        assert results[1].filename_hash == results[1].error.filename_hash
    finally:
        for result in results:
            cleanup_temp_dir(result.temp_dir)
