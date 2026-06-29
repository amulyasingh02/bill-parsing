from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile

from app.api.dependencies import Authenticated, get_request_id
from app.core.errors import AppError
from app.pipeline.documents import (
    cleanup_temp_dir,
    create_request_temp_dir,
    store_upload_file,
    store_upload_files_individually,
)
from app.schemas.api import (
    BatchItemError,
    BatchItemSuccess,
    ExtractBatchResponse,
    ExtractBillResponse,
)
from app.schemas.errors import ErrorDetail


router = APIRouter(
    prefix="/v1/bills",
    tags=["bill extraction"],
)


@router.post("/extract", response_model=ExtractBillResponse)
async def extract_bill(
    file: Annotated[UploadFile, File(...)],
    authenticated: Authenticated,
    request_id: Annotated[str, Depends(get_request_id)],
) -> ExtractBillResponse:
    del authenticated

    temp_dir = create_request_temp_dir(request_id)

    try:
        document = await store_upload_file(file, temp_dir)

        from app.pipeline.extractor import extract_document

        result = await extract_document(document)
        return ExtractBillResponse.from_pipeline_result(
            request_id=request_id,
            result=result,
        )
    finally:
        cleanup_temp_dir(temp_dir)


@router.post("/extract-batch", response_model=ExtractBatchResponse)
async def extract_bill_batch(
    files: Annotated[list[UploadFile], File(...)],
    authenticated: Authenticated,
    request_id: Annotated[str, Depends(get_request_id)],
) -> ExtractBatchResponse:
    del authenticated

    stored_uploads = await store_upload_files_individually(
        files,
        request_id=request_id,
    )
    results: list[BatchItemSuccess | BatchItemError] = []

    from app.pipeline.extractor import extract_document

    for stored_upload in stored_uploads:
        document = stored_upload.document
        filename_hash = stored_upload.filename_hash

        try:
            if stored_upload.error is not None:
                raise stored_upload.error

            if document is None:
                raise AppError(
                    "File was not stored.",
                    code="upload_not_stored",
                    stage="upload",
                    status_code=500,
                )

            extraction_result = await extract_document(document)
            response = ExtractBillResponse.from_pipeline_result(
                request_id=request_id,
                result=extraction_result,
            )
            results.append(
                BatchItemSuccess(
                    filename_hash=document.filename_hash,
                    result=response,
                )
            )
        except AppError as exc:
            results.append(
                BatchItemError(
                    filename_hash=exc.filename_hash or filename_hash,
                    error=ErrorDetail(
                        code=exc.code,
                        message=exc.message,
                        stage=exc.stage,
                        filename_hash=exc.filename_hash or filename_hash,
                    ),
                )
            )
        finally:
            cleanup_temp_dir(stored_upload.temp_dir)

    return ExtractBatchResponse(
        request_id=request_id,
        results=results,
    )
