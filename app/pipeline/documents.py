from __future__ import annotations

import re
import shutil
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import settings
from app.core.errors import DocumentError
from app.utils.hashing import hash_text, new_sha256_hasher


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".jfif"}


@dataclass(frozen=True)
class StoredDocument:
    original_filename: str
    safe_filename: str
    filename_hash: str
    content_hash: str
    content_type: str | None
    extension: str
    size_bytes: int
    path: Path
    temp_dir: Path

    @property
    def is_pdf(self) -> bool:
        return self.extension == ".pdf"

    @property
    def is_image(self) -> bool:
        return self.extension in IMAGE_EXTENSIONS


@dataclass(frozen=True)
class StoredUploadResult:
    temp_dir: Path
    document: StoredDocument | None = None
    error: DocumentError | None = None

    @property
    def filename_hash(self) -> str | None:
        if self.document is not None:
            return self.document.filename_hash

        if self.error is not None:
            return self.error.filename_hash

        return None

    @property
    def is_success(self) -> bool:
        return self.document is not None and self.error is None


def create_request_temp_dir(request_id: str | None = None) -> Path:
    prefix = f"bill-extract-{request_id or uuid4().hex}-"
    return Path(tempfile.mkdtemp(prefix=prefix))


def cleanup_temp_dir(temp_dir: Path) -> None:
    shutil.rmtree(temp_dir, ignore_errors=True)


def sanitize_filename(filename: str | None) -> str:
    if not filename:
        return f"upload-{uuid4().hex}"

    name = Path(filename).name.strip()
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")

    if not name:
        return f"upload-{uuid4().hex}"

    return name


def validate_batch_size(
    files: Iterable[UploadFile],
    *,
    max_batch_size: int | None = None,
) -> list[UploadFile]:
    upload_files = list(files)
    batch_limit = max_batch_size or settings.max_batch_size

    if not upload_files:
        raise DocumentError(
            "At least one file is required.",
            code="empty_batch",
        )

    if len(upload_files) > batch_limit:
        raise DocumentError(
            f"Batch size exceeds maximum of {batch_limit} files.",
            code="batch_too_large",
        )

    return upload_files


def validate_file_metadata(upload_file: UploadFile) -> tuple[str, str, str | None]:
    original_filename = upload_file.filename or ""
    safe_filename = sanitize_filename(original_filename)
    extension = Path(safe_filename).suffix.lower()
    content_type = upload_file.content_type
    filename_hash = hash_text(original_filename or safe_filename)

    if extension not in settings.supported_extensions:
        raise DocumentError(
            f"Unsupported file extension: {extension or 'none'}.",
            code="unsupported_file_type",
            filename_hash=filename_hash,
        )

    if content_type and content_type != "application/octet-stream":
        normalized_content_type = content_type.lower()

        if normalized_content_type not in settings.supported_mime_types:
            raise DocumentError(
                f"Unsupported MIME type: {content_type}.",
                code="unsupported_mime_type",
                filename_hash=filename_hash,
            )

    return safe_filename, extension, content_type


async def store_upload_file(
    upload_file: UploadFile,
    temp_dir: Path,
    *,
    max_size_bytes: int | None = None,
) -> StoredDocument:
    safe_filename, extension, content_type = validate_file_metadata(upload_file)
    original_filename = upload_file.filename or safe_filename
    filename_hash = hash_text(original_filename)
    max_bytes = max_size_bytes or settings.max_file_size_bytes
    destination_path = temp_dir / f"{uuid4().hex}{extension}"
    content_hasher = new_sha256_hasher()
    size_bytes = 0

    temp_dir.mkdir(parents=True, exist_ok=True)

    try:
        with destination_path.open("wb") as destination:
            while True:
                chunk = await upload_file.read(settings.upload_chunk_size_bytes)
                if not chunk:
                    break

                size_bytes += len(chunk)
                if size_bytes > max_bytes:
                    raise DocumentError(
                        f"File exceeds maximum size of {max_bytes} bytes.",
                        code="file_too_large",
                        filename_hash=filename_hash,
                    )

                content_hasher.update(chunk)
                destination.write(chunk)
    except DocumentError:
        destination_path.unlink(missing_ok=True)
        raise

    if size_bytes == 0:
        destination_path.unlink(missing_ok=True)
        raise DocumentError(
            "Uploaded file is empty.",
            code="empty_file",
            filename_hash=filename_hash,
        )

    await upload_file.seek(0)

    return StoredDocument(
        original_filename=original_filename,
        safe_filename=safe_filename,
        filename_hash=filename_hash,
        content_hash=content_hasher.hexdigest(),
        content_type=content_type,
        extension=extension,
        size_bytes=size_bytes,
        path=destination_path,
        temp_dir=temp_dir,
    )


async def store_upload_files_individually(
    upload_files: Iterable[UploadFile],
    *,
    request_id: str | None = None,
    max_batch_size: int | None = None,
    max_size_bytes: int | None = None,
) -> list[StoredUploadResult]:
    validated_files = validate_batch_size(
        upload_files,
        max_batch_size=max_batch_size,
    )

    results = []
    for upload_file in validated_files:
        temp_dir = create_request_temp_dir(request_id)

        try:
            document = await store_upload_file(
                upload_file,
                temp_dir,
                max_size_bytes=max_size_bytes,
            )
            results.append(
                StoredUploadResult(
                    temp_dir=temp_dir,
                    document=document,
                )
            )
        except DocumentError as exc:
            results.append(
                StoredUploadResult(
                    temp_dir=temp_dir,
                    error=exc,
                )
            )

    return results
