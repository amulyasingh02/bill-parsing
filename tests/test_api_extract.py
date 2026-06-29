from __future__ import annotations

import sys
import types
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

import app.main as main
from app.api import routes as bill_routes
from app.api import health as health_api
from app.core.errors import DocumentError
from app.pipeline.documents import StoredDocument, StoredUploadResult
from app.schemas.bill import BillData


def fake_document(*, filename_hash: str = "filename-hash") -> StoredDocument:
    return StoredDocument(
        original_filename="bill.pdf",
        safe_filename="bill.pdf",
        filename_hash=filename_hash,
        content_hash="content-hash",
        content_type="application/pdf",
        extension=".pdf",
        size_bytes=7,
        path=Path("bill.pdf"),
        temp_dir=Path("."),
    )


def install_fake_extractor(monkeypatch, result) -> None:
    fake_module = types.ModuleType("app.pipeline.extractor")

    async def fake_extract_document(document):
        return result

    fake_module.extract_document = fake_extract_document
    monkeypatch.setitem(sys.modules, "app.pipeline.extractor", fake_module)


def pipeline_result() -> SimpleNamespace:
    return SimpleNamespace(
        data=BillData(vendor_name="Vendor", total_amount=100),
        confidence_score=0.8,
        metadata=SimpleNamespace(
            filename_hash="filename-hash",
            content_hash="content-hash",
            file_type=".pdf",
            page_count=1,
            ocr_character_count=50,
            processing_duration_seconds=0.2,
            model_name="qwen",
        ),
        validation_warnings=[],
    )


def test_root_returns_app_identity() -> None:
    client = TestClient(main.create_app())

    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "name": main.settings.app_name,
        "version": main.settings.app_version,
        "status": "running",
    }
    assert response.headers["X-Request-ID"]


def test_health_reports_ok_when_vllm_is_ready(monkeypatch) -> None:
    async def fake_check_vllm_health() -> bool:
        return True

    monkeypatch.setattr(health_api, "check_vllm_health", fake_check_vllm_health)
    client = TestClient(main.create_app())

    response = client.get("/health", headers={"X-Request-ID": "req-123"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req-123"
    assert response.json()["status"] == "ok"
    assert response.json()["vllm"] == {
        "ready": True,
        "base_url": main.settings.vllm_base_url,
        "model": main.settings.vllm_model_name,
    }


def test_health_reports_degraded_when_vllm_is_not_ready(monkeypatch) -> None:
    async def fake_check_vllm_health() -> bool:
        return False

    monkeypatch.setattr(health_api, "check_vllm_health", fake_check_vllm_health)
    client = TestClient(main.create_app())

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert response.json()["vllm"]["ready"] is False


def test_app_error_handler_returns_public_error_envelope() -> None:
    app = main.create_app()

    @app.get("/raise-document-error")
    async def raise_document_error():
        raise DocumentError(
            "Unsupported file extension: txt.",
            code="unsupported_file_type",
            filename_hash="filename-hash",
        )

    client = TestClient(app)

    response = client.get(
        "/raise-document-error",
        headers={"X-Request-ID": "req-456"},
    )

    assert response.status_code == 400
    assert response.headers["X-Request-ID"] == "req-456"
    assert response.json() == {
        "request_id": "req-456",
        "error": {
            "code": "unsupported_file_type",
            "message": "Unsupported file extension: txt.",
            "stage": "upload",
            "filename_hash": "filename-hash",
        },
    }


def test_extract_bill_endpoint_returns_pipeline_result(monkeypatch) -> None:
    async def fake_store_upload_file(upload_file, temp_dir):
        return fake_document()

    monkeypatch.setattr(bill_routes, "store_upload_file", fake_store_upload_file)
    install_fake_extractor(monkeypatch, pipeline_result())
    client = TestClient(main.create_app())

    response = client.post(
        "/v1/bills/extract",
        files={"file": ("bill.pdf", b"content", "application/pdf")},
        headers={"X-Request-ID": "req-extract"},
    )

    assert response.status_code == 200
    assert response.json()["request_id"] == "req-extract"
    assert response.json()["data"]["vendor_name"] == "Vendor"
    assert response.json()["confidence_score"] == 0.8
    assert response.json()["metadata"]["filename_hash"] == "filename-hash"


def test_extract_batch_returns_mixed_success_and_error(monkeypatch) -> None:
    async def fake_store_upload_files_individually(files, *, request_id):
        return [
            StoredUploadResult(
                temp_dir=Path("."),
                document=fake_document(filename_hash="good-hash"),
            ),
            StoredUploadResult(
                temp_dir=Path("."),
                error=DocumentError(
                    "Unsupported file extension: txt.",
                    code="unsupported_file_type",
                    filename_hash="bad-hash",
                ),
            ),
        ]

    monkeypatch.setattr(
        bill_routes,
        "store_upload_files_individually",
        fake_store_upload_files_individually,
    )
    monkeypatch.setattr(bill_routes, "cleanup_temp_dir", lambda temp_dir: None)
    install_fake_extractor(monkeypatch, pipeline_result())
    client = TestClient(main.create_app())

    response = client.post(
        "/v1/bills/extract-batch",
        files=[
            ("files", ("good.pdf", b"content", "application/pdf")),
            ("files", ("bad.txt", b"content", "text/plain")),
        ],
        headers={"X-Request-ID": "req-batch"},
    )

    assert response.status_code == 200
    assert response.json()["request_id"] == "req-batch"
    assert response.json()["results"][0]["status"] == "success"
    assert response.json()["results"][0]["filename_hash"] == "good-hash"
    assert response.json()["results"][1] == {
        "status": "error",
        "filename_hash": "bad-hash",
        "error": {
            "code": "unsupported_file_type",
            "message": "Unsupported file extension: txt.",
            "stage": "upload",
            "filename_hash": "bad-hash",
        },
    }
