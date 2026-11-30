# -*- coding: utf-8 -*-
"""多 provider 的 OpenAI 兼容对话调用（DeepSeek / DashScope / 智谱）。

统一走 generic.http_request（鉴权按 provider 配置注入），审计记录 model/tokens。
"""

from __future__ import annotations

from .audit import AuditLog, now_ms
from .errors import ApiHubError
from .generic import http_request
from .providers import PROVIDERS

LLM_PROVIDERS = tuple(pid for pid, spec in PROVIDERS.items()
                      if spec.get("category") == "llm" and spec.get("status") == "ready")


def _audit(**kwargs) -> None:
    try:
        AuditLog().append(provider=kwargs.pop("provider"), **kwargs)
    except OSError:
        pass


def chat(provider: str, messages: list[dict], *, model: str | None = None,
         max_tokens: int = 2048, temperature: float = 0.2,
         json_mode: bool = False) -> dict:
    spec = PROVIDERS.get(provider)
    if not spec or spec.get("category") != "llm":
        raise ApiHubError(f"不是可用的 LLM provider：{provider}（可用：{LLM_PROVIDERS}）",
                          provider=provider)
    if not messages:
        raise ApiHubError("messages 不能为空", provider=provider)
    payload: dict = {
        "model": model or spec.get("default_model") or "default",
        "messages": messages,
        "max_tokens": int(max_tokens),
        "temperature": float(temperature),
        "stream": False,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    path = str(spec.get("chat_path") or "/v1/chat/completions")
    started = now_ms()
    status, raw = http_request(provider, "POST", path, json_body=payload)
    import json
    try:
        body = json.loads(raw)
    except ValueError:
        raise ApiHubError("响应不是合法 JSON", provider=provider, status=status) from None
    choices = body.get("choices") or []
    if not choices:
        raise ApiHubError("响应缺少 choices", provider=provider, status=status)
    content = (choices[0].get("message") or {}).get("content") or ""
    usage = body.get("usage") or {}
    _audit(provider=provider, action="chat", endpoint=path, http_status=status, ok=True,
           duration_ms=now_ms() - started, tokens=int(usage.get("total_tokens") or 0),
           extra={"model": str(body.get("model") or payload["model"])})
    return {
        "content": content,
        "usage": usage,
        "model": body.get("model") or payload["model"],
        "request_id": str(body.get("id") or ""),
    }
