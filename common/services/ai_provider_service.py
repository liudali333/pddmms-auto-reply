# -*- coding: utf-8 -*-
"""AI 服务商工具（精简版）：仅保留类型规范化与默认地址映射。"""
from __future__ import annotations

from typing import Any, Dict

VALID_AI_PROVIDER_TYPES: frozenset[str] = frozenset(
    {"openai_compatible", "anthropic", "gemini", "dashscope_app"}
)

AI_PROVIDER_DEFAULT_BASE_URLS: Dict[str, str] = {
    "openai_compatible": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "anthropic": "https://api.anthropic.com",
    "gemini": "https://generativelanguage.googleapis.com",
    "dashscope_app": "https://dashscope.aliyuncs.com/api/v1/apps/{app_id}/completion",
}


def clean_ai_text(value: Any) -> str:
    return str(value or "").replace("\r", "").replace("\n", "").strip()


def normalize_ai_provider_type(
    provider_type: Any = None, base_url: Any = "", model_name: Any = ""
) -> str:
    """规范化接口类型，兼容别名与历史无此字段的旧配置。"""
    provider = clean_ai_text(provider_type).lower().replace("-", "_")
    aliases = {
        "openai": "openai_compatible",
        "openai_compatible": "openai_compatible",
        "qwen": "openai_compatible",
        "dashscope_compatible": "openai_compatible",
        "anthropic": "anthropic",
        "claude": "anthropic",
        "gemini": "gemini",
        "google_gemini": "gemini",
        "dashscope_app": "dashscope_app",
    }
    if provider in aliases:
        return aliases[provider]
    if provider in VALID_AI_PROVIDER_TYPES:
        return provider

    base = clean_ai_text(base_url).lower()
    model = clean_ai_text(model_name).lower()
    if "dashscope.aliyuncs.com" in base and "/apps/" in base:
        return "dashscope_app"
    if "generativelanguage.googleapis.com" in base:
        return "gemini"
    if "api.anthropic.com" in base:
        return "anthropic"
    if not base and "gemini" in model:
        return "gemini"
    if not base and "claude" in model:
        return "anthropic"
    return "openai_compatible"


__all__ = [
    "VALID_AI_PROVIDER_TYPES",
    "AI_PROVIDER_DEFAULT_BASE_URLS",
    "normalize_ai_provider_type",
]
