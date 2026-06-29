from __future__ import annotations

import httpx
import pytest

from app.core.errors import LlmError
from app.pipeline import llm


class FakeAsyncClient:
    def __init__(
        self,
        *,
        timeout: float,
        get_response: httpx.Response | Exception | None = None,
        post_response: httpx.Response | Exception | None = None,
    ) -> None:
        self.timeout = timeout
        self.get_response = get_response
        self.post_response = post_response
        self.post_payload: dict | None = None

    async def __aenter__(self) -> "FakeAsyncClient":
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def get(self, url: str) -> httpx.Response:
        if isinstance(self.get_response, Exception):
            raise self.get_response

        assert url == llm.vllm_models_url()
        assert self.get_response is not None
        return self.get_response

    async def post(self, url: str, *, json: dict) -> httpx.Response:
        if isinstance(self.post_response, Exception):
            raise self.post_response

        assert url == llm.vllm_chat_completions_url()
        self.post_payload = json
        assert self.post_response is not None
        return self.post_response


def response(status_code: int, payload: dict) -> httpx.Response:
    return httpx.Response(
        status_code=status_code,
        json=payload,
        request=httpx.Request("GET", "http://vllm.test"),
    )


def test_build_chat_completion_payload_is_deterministic() -> None:
    payload = llm.build_chat_completion_payload("Extract this bill")

    assert payload["model"] == llm.settings.vllm_model_name
    assert payload["temperature"] == 0.0
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][1] == {
        "role": "user",
        "content": "Extract this bill",
    }


@pytest.mark.asyncio
async def test_check_vllm_health_returns_true_for_success(monkeypatch) -> None:
    fake_client = FakeAsyncClient(
        timeout=llm.settings.vllm_health_timeout_seconds,
        get_response=response(200, {"data": []}),
    )
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda timeout: fake_client)

    assert await llm.check_vllm_health() is True


@pytest.mark.asyncio
async def test_check_vllm_health_returns_false_for_http_error(monkeypatch) -> None:
    fake_client = FakeAsyncClient(
        timeout=llm.settings.vllm_health_timeout_seconds,
        get_response=response(500, {"error": "down"}),
    )
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda timeout: fake_client)

    assert await llm.check_vllm_health() is False


@pytest.mark.asyncio
async def test_extract_bill_json_returns_message_content(monkeypatch) -> None:
    fake_client = FakeAsyncClient(
        timeout=llm.settings.vllm_timeout_seconds,
        post_response=response(
            200,
            {
                "choices": [
                    {
                        "message": {
                            "content": "{\"vendor_name\":\"Hotel\"}",
                        }
                    }
                ]
            },
        ),
    )
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda timeout: fake_client)

    content = await llm.extract_bill_json("prompt", filename_hash="hash")

    assert content == "{\"vendor_name\":\"Hotel\"}"
    assert fake_client.post_payload is not None
    assert fake_client.post_payload["messages"][1]["content"] == "prompt"


@pytest.mark.asyncio
async def test_extract_bill_json_raises_for_timeout(monkeypatch) -> None:
    fake_client = FakeAsyncClient(
        timeout=llm.settings.vllm_timeout_seconds,
        post_response=httpx.TimeoutException("too slow"),
    )
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda timeout: fake_client)

    with pytest.raises(LlmError) as exc_info:
        await llm.extract_bill_json("prompt", filename_hash="hash")

    assert exc_info.value.code == "llm_timeout"
    assert exc_info.value.status_code == 504


@pytest.mark.asyncio
async def test_extract_bill_json_raises_for_invalid_response_shape(monkeypatch) -> None:
    fake_client = FakeAsyncClient(
        timeout=llm.settings.vllm_timeout_seconds,
        post_response=response(200, {"choices": []}),
    )
    monkeypatch.setattr(llm.httpx, "AsyncClient", lambda timeout: fake_client)

    with pytest.raises(LlmError) as exc_info:
        await llm.extract_bill_json("prompt", filename_hash="hash")

    assert exc_info.value.code == "llm_invalid_response"
