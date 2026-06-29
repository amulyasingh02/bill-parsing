from __future__ import annotations

from typing import Any

import httpx

from app.core.config import settings
from app.core.errors import LlmError


def vllm_chat_completions_url() -> str:
    return f"{settings.vllm_base_url.rstrip('/')}/chat/completions"


def vllm_models_url() -> str:
    return f"{settings.vllm_base_url.rstrip('/')}/models"


def build_chat_completion_payload(prompt: str) -> dict[str, Any]:
    return {
        "model": settings.vllm_model_name,
        "messages": [
            {
                "role": "system",
                "content": "You extract bill data and return only valid JSON.",
            },
            {
                "role": "user",
                "content": prompt,
            },
        ],
        "temperature": settings.vllm_temperature,
        "max_tokens": settings.vllm_max_tokens,
    }


async def check_vllm_health() -> bool:
    try:
        async with httpx.AsyncClient(
            timeout=settings.vllm_health_timeout_seconds
        ) as client:
            response = await client.get(vllm_models_url())
            response.raise_for_status()
    except httpx.HTTPError:
        return False

    return True


async def extract_bill_json(
    prompt: str,
    *,
    filename_hash: str | None = None,
) -> str:
    payload = build_chat_completion_payload(prompt)

    try:
        async with httpx.AsyncClient(timeout=settings.vllm_timeout_seconds) as client:
            response = await client.post(
                vllm_chat_completions_url(),
                json=payload,
            )
            response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise LlmError(
            "vLLM request timed out.",
            code="llm_timeout",
            filename_hash=filename_hash,
            status_code=504,
        ) from exc
    except httpx.HTTPError as exc:
        raise LlmError(
            "vLLM request failed.",
            code="llm_request_failed",
            filename_hash=filename_hash,
        ) from exc

    try:
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        print("vLLM response content:", content)  # Debugging line
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise LlmError(
            "vLLM returned an invalid response shape.",
            code="llm_invalid_response",
            filename_hash=filename_hash,
        ) from exc

    if not isinstance(content, str) or not content.strip():
        raise LlmError(
            "vLLM returned an empty response.",
            code="llm_empty_response",
            filename_hash=filename_hash,
        )

    return content
