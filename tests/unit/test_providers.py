"""Provider presets and DeepSeek JSON Output behavior."""

from __future__ import annotations

import json

import httpx
import pytest
from pydantic import ValidationError

from labloop.config import (
    LLM_PROVIDER_PRESETS,
    LLM_PROVIDERS,
    ConfigError,
    LabloopConfig,
    llm_api_key,
    llm_ready,
    load_config,
    resolve_llm_config,
)
from labloop.errors import LlmError
from labloop.llm import LlmClient


def test_deepseek_preset_resolves_defaults(monkeypatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-key")
    config = LabloopConfig()
    config.llm.provider = "deepseek"
    resolved = resolve_llm_config(config)
    assert resolved.provider == "deepseek"
    assert resolved.base_url == "https://api.deepseek.com"
    assert resolved.model == "deepseek-flash"
    assert resolved.json_mode is True
    assert llm_ready(config) == (True, "")


def test_explicit_endpoint_and_model_override_preset(monkeypatch) -> None:
    monkeypatch.setenv("LABLOOP_LLM_API_KEY", "generic-key")
    config = LabloopConfig()
    config.llm.provider = "deepseek"
    config.llm.base_url = "https://proxy.example/v1"
    config.llm.model = "custom-model"
    config.llm.json_mode = False
    resolved = resolve_llm_config(config)
    assert resolved.base_url == "https://proxy.example/v1"
    assert resolved.model == "custom-model"
    assert resolved.json_mode is False
    assert llm_ready(config) == (True, "")


def test_env_provider_and_json_mode_override(monkeypatch) -> None:
    monkeypatch.setenv("LABLOOP_LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("LABLOOP_LLM_JSON_MODE", "true")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-key")
    monkeypatch.delenv("LABLOOP_LLM_API_KEY", raising=False)
    monkeypatch.delenv("LABLOOP_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LABLOOP_LLM_MODEL", raising=False)
    config = load_config()
    assert config.llm.provider == "deepseek"
    assert config.llm.json_mode is True
    assert llm_ready(config) == (True, "")


def test_invalid_provider_is_rejected() -> None:
    with pytest.raises(ValidationError):
        LabloopConfig.model_validate({"llm": {"provider": "not-a-provider"}})
    assert "deepseek" in LLM_PROVIDER_PRESETS
    assert "custom" in LLM_PROVIDERS


def test_invalid_provider_env_is_a_structured_config_error(monkeypatch) -> None:
    monkeypatch.setenv("LABLOOP_LLM_PROVIDER", "not-a-provider")
    with pytest.raises(ConfigError) as excinfo:
        load_config()
    assert excinfo.value.code == "CONFIG_INVALID"


def test_deepseek_key_fallback_order(monkeypatch) -> None:
    monkeypatch.delenv("LABLOOP_LLM_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-key")
    assert llm_api_key("deepseek") == "ds-key"
    monkeypatch.setenv("LABLOOP_LLM_API_KEY", "labloop-key")
    assert llm_api_key("deepseek") == "labloop-key"
    assert llm_api_key("custom") == "labloop-key"


def test_deepseek_request_uses_json_output(monkeypatch) -> None:
    monkeypatch.delenv("LABLOOP_LLM_API_KEY", raising=False)
    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-key")
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["payload"] = json.loads(request.content)
        content = json.dumps({"ok": True})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    config = LabloopConfig()
    config.llm.provider = "deepseek"
    client = LlmClient(config, transport=httpx.MockTransport(handler))
    assert client.chat_json(system="return json", user="hello") == {"ok": True}
    assert seen["url"] == "https://api.deepseek.com/chat/completions"
    assert seen["auth"] == "Bearer ds-key"
    payload = seen["payload"]
    assert isinstance(payload, dict)
    assert payload["model"] == "deepseek-flash"
    assert payload["response_format"] == {"type": "json_object"}


def test_deepseek_json_mode_can_be_disabled(monkeypatch) -> None:
    monkeypatch.setenv("LABLOOP_LLM_API_KEY", "key")

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert "response_format" not in body
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps({"ok": True})}}]},
        )

    config = LabloopConfig()
    config.llm.provider = "deepseek"
    config.llm.json_mode = False
    assert LlmClient(config, transport=httpx.MockTransport(handler)).chat_json(system="json", user="hello") == {
        "ok": True
    }


def test_json_mode_blank_content_is_an_output_error(monkeypatch) -> None:
    monkeypatch.setenv("LABLOOP_LLM_API_KEY", "key")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "   "}}]})

    config = LabloopConfig()
    config.llm.provider = "deepseek"
    client = LlmClient(config, transport=httpx.MockTransport(handler))
    with pytest.raises(LlmError) as excinfo:
        client.chat_json(system="json", user="hello")
    assert excinfo.value.code == "LLM_OUTPUT_INVALID"


def test_deepseek_ready_requires_a_key(monkeypatch) -> None:
    monkeypatch.delenv("LABLOOP_LLM_API_KEY", raising=False)
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    config = LabloopConfig()
    config.llm.provider = "deepseek"
    ready, reason = llm_ready(config)
    assert ready is False
    assert "DEEPSEEK_API_KEY" in reason
