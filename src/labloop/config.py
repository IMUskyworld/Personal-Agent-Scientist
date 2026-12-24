"""Configuration loading (DEVELOPMENT.md §15).

Search order: ``--config`` > ``./labloop.toml`` > user config. Environment variables
override file values. The LLM API key lives **only** in the environment and is never
part of the config model or any artifact.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError, field_validator

from labloop.errors import CONFIG_INVALID, ConfigError


@dataclass(frozen=True)
class ProviderPreset:
    base_url: str
    model: str | None = None
    json_mode: bool = False


#: Presets are only defaults: an explicitly configured base_url/model/json_mode wins.
LLM_PROVIDER_PRESETS: dict[str, ProviderPreset] = {
    "custom": ProviderPreset(base_url="", model=None, json_mode=False),
    "deepseek": ProviderPreset(
        base_url="https://api.deepseek.com",
        model="deepseek-flash",
        json_mode=True,
    ),
    "qwen": ProviderPreset(
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        model=None,
        json_mode=False,
    ),
}
LLM_PROVIDERS = tuple(LLM_PROVIDER_PRESETS)


class LlmConfig(BaseModel):
    enabled: bool = False
    provider: str = "custom"
    base_url: str | None = None
    model: str | None = None
    #: ``None`` means "use the provider default"; DeepSeek defaults to JSON Output.
    json_mode: bool | None = None

    @field_validator("provider")
    @classmethod
    def _validate_provider(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in LLM_PROVIDER_PRESETS:
            choices = ", ".join(LLM_PROVIDERS)
            raise ValueError(f"未知 LLM provider：{value!r}（可选：{choices}）")
        return normalized


class DefaultsConfig(BaseModel):
    timeout_s: float = 1800.0
    max_runs: int = 16
    max_rounds: int = 3


class LabloopConfig(BaseModel):
    defaults: DefaultsConfig = Field(default_factory=DefaultsConfig)
    llm: LlmConfig = Field(default_factory=LlmConfig)


@dataclass(frozen=True)
class EffectiveLlmConfig:
    """Resolved LLM settings after provider defaults are applied."""

    provider: str
    base_url: str | None
    model: str | None
    json_mode: bool


def resolve_llm_config(config: LabloopConfig) -> EffectiveLlmConfig:
    provider = config.llm.provider.strip().lower()
    preset = LLM_PROVIDER_PRESETS.get(provider, LLM_PROVIDER_PRESETS["custom"])
    base_url = config.llm.base_url or preset.base_url or None
    model = config.llm.model or preset.model or None
    json_mode = preset.json_mode if config.llm.json_mode is None else config.llm.json_mode
    return EffectiveLlmConfig(
        provider=provider,
        base_url=base_url,
        model=model,
        json_mode=json_mode,
    )


def user_config_path() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "labloop" / "config.toml"
    return Path.home() / ".config" / "labloop" / "config.toml"


def find_config_path(explicit: str | None, cwd: Path | None = None) -> Path | None:
    if explicit:
        path = Path(explicit)
        if not path.is_file():
            raise ConfigError(f"配置文件不存在：{path}", code=CONFIG_INVALID, details={"path": str(path)})
        return path
    local = (cwd or Path.cwd()) / "labloop.toml"
    if local.is_file():
        return local
    fallback = user_config_path()
    return fallback if fallback.is_file() else None


def load_config(explicit_path: str | None = None, cwd: Path | None = None) -> LabloopConfig:
    path = find_config_path(explicit_path, cwd)
    data: dict[str, object] = {}
    if path is not None:
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as exc:
            raise ConfigError(
                f"无法解析配置文件：{path}",
                code=CONFIG_INVALID,
                details={"path": str(path), "reason": f"{type(exc).__name__}: {exc}"},
            ) from exc
    try:
        config = LabloopConfig.model_validate(data)
    except ValidationError as exc:
        raise ConfigError(
            f"配置文件字段无效：{path}",
            code=CONFIG_INVALID,
            details={"path": str(path), "reason": exc.errors()[:5]},
        ) from exc
    _apply_env_overrides(config)
    return config


def _apply_env_overrides(config: LabloopConfig) -> None:
    provider = os.environ.get("LABLOOP_LLM_PROVIDER")
    if provider:
        # Reuse the pydantic validator, but surface a structured ConfigError (the
        # CLI catches LabloopError; a raw ValidationError would leak a traceback).
        try:
            config.llm.provider = LlmConfig.model_validate({"provider": provider}).provider
        except ValidationError as exc:
            raise ConfigError(
                f"LABLOOP_LLM_PROVIDER 无效：{provider!r}（可选：{', '.join(LLM_PROVIDERS)}）",
                code=CONFIG_INVALID,
                details={"env": "LABLOOP_LLM_PROVIDER", "value": provider},
            ) from exc
    base_url = os.environ.get("LABLOOP_LLM_BASE_URL")
    if base_url:
        config.llm.base_url = base_url
    model = os.environ.get("LABLOOP_LLM_MODEL")
    if model:
        config.llm.model = model
    json_mode = os.environ.get("LABLOOP_LLM_JSON_MODE")
    if json_mode:
        normalized = json_mode.strip().lower()
        if normalized not in {"1", "true", "yes", "on", "0", "false", "no", "off"}:
            raise ConfigError(
                f"LABLOOP_LLM_JSON_MODE 无效：{json_mode!r}",
                code=CONFIG_INVALID,
                details={"env": "LABLOOP_LLM_JSON_MODE", "value": json_mode},
            )
        config.llm.json_mode = normalized in {"1", "true", "yes", "on"}


def llm_api_key(provider: str = "custom") -> str | None:
    """Read the LLM API key from the environment at call time; never persist it.

    ``LABLOOP_LLM_API_KEY`` is the provider-neutral key. For DeepSeek, its standard
    ``DEEPSEEK_API_KEY`` variable is accepted as a fallback.
    """
    if key := os.environ.get("LABLOOP_LLM_API_KEY"):
        return key
    if provider == "deepseek":
        return os.environ.get("DEEPSEEK_API_KEY") or None
    return None


def llm_ready(config: LabloopConfig) -> tuple[bool, str]:
    """Return (ready, reason-when-not-ready).

    Ready = endpoint + model + key are all present. A provider preset can supply
    the endpoint/model (for example ``provider = "deepseek"``); an explicitly
    configured base_url or enabled flag still counts as "the user wants the LLM".
    """
    settings = resolve_llm_config(config)
    if not (config.llm.enabled or settings.base_url):
        return False, "LLM 未启用（labloop.toml 里把 llm.enabled 设为 true，或设置 LABLOOP_LLM_BASE_URL）"
    if not settings.base_url:
        return False, "未配置 LLM 端点（llm.base_url、provider 预设或 LABLOOP_LLM_BASE_URL）"
    if not settings.model:
        return False, "未配置 LLM 模型名（llm.model、provider 预设或 LABLOOP_LLM_MODEL）"
    if not llm_api_key(settings.provider):
        if settings.provider == "deepseek":
            return False, "未配置 LLM API key（环境变量 LABLOOP_LLM_API_KEY 或 DEEPSEEK_API_KEY）"
        return False, "未配置 LLM API key（环境变量 LABLOOP_LLM_API_KEY）"
    return True, ""
