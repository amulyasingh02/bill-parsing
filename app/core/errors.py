from __future__ import annotations


class AppError(Exception):
    def __init__(
        self,
        message: str,
        *,
        code: str,
        stage: str,
        filename_hash: str | None = None,
        status_code: int = 400,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.stage = stage
        self.filename_hash = filename_hash
        self.status_code = status_code


class DocumentError(AppError):
    def __init__(
        self,
        message: str,
        *,
        code: str,
        filename_hash: str | None = None,
        status_code: int = 400,
    ) -> None:
        super().__init__(
            message,
            code=code,
            stage="upload",
            filename_hash=filename_hash,
            status_code=status_code,
        )


class PdfError(AppError):
    def __init__(
        self,
        message: str,
        *,
        code: str,
        filename_hash: str | None = None,
        status_code: int = 422,
    ) -> None:
        super().__init__(
            message,
            code=code,
            stage="ocr",
            filename_hash=filename_hash,
            status_code=status_code,
        )


class OcrError(AppError):
    def __init__(
        self,
        message: str,
        *,
        code: str,
        filename_hash: str | None = None,
        status_code: int = 422,
    ) -> None:
        super().__init__(
            message,
            code=code,
            stage="ocr",
            filename_hash=filename_hash,
            status_code=status_code,
        )


class LlmError(AppError):
    def __init__(
        self,
        message: str,
        *,
        code: str,
        filename_hash: str | None = None,
        status_code: int = 502,
    ) -> None:
        super().__init__(
            message,
            code=code,
            stage="llm",
            filename_hash=filename_hash,
            status_code=status_code,
        )


class BillValidationError(AppError):
    def __init__(
        self,
        message: str,
        *,
        code: str,
        filename_hash: str | None = None,
        status_code: int = 422,
    ) -> None:
        super().__init__(
            message,
            code=code,
            stage="validation",
            filename_hash=filename_hash,
            status_code=status_code,
        )
