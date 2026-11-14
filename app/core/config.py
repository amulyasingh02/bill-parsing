from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "bill-extractor-api"
    app_version: str = "0.1.0"
    api_key: str | None = None
    log_level: str = "INFO"
    log_format: str = "json"

    max_file_size_mb: int = 20
    max_batch_size: int = 10
    upload_chunk_size_bytes: int = 1024 * 1024
    pdf_render_dpi: int = 200
    pdf_image_format: str = "png"
    min_ocr_text_chars: int = 20
    ocr_language: str = "en"
    ocr_use_angle_cls: bool = True
    ocr_page_separator: str = "\n\n"
    llm_prompt_max_ocr_chars: int = 12000

    prompt_containn_layout_text: bool = False

    vllm_base_url: str = "http://127.0.0.1:11434/v1"
    vllm_model_name: str = "qwen3:1.7b"
    vllm_timeout_seconds: float = 60.0
    vllm_temperature: float = 0.0
    vllm_max_tokens: int = 15048
    vllm_health_timeout_seconds: float = 5.0

    supported_extensions: tuple[str, ...] = (
        ".pdf",
        ".jpg",
        ".jpeg",
        ".png",
        ".jfif",
    )
    supported_mime_types: tuple[str, ...] = (
        "application/pdf",
        "image/jpeg",
        "image/jpg",
        "image/png",
        "image/pjpeg",
        "image/x-png",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @field_validator("api_key", mode="before")
    @classmethod
    def empty_api_key_is_disabled(cls, value: str | None) -> str | None:
        if value is None:
            return None

        if isinstance(value, str) and not value.strip():
            return None

        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
