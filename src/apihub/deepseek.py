# -*- coding: utf-8 -*-
"""DeepSeek 对话补全客户端（v0.1，OpenAI 兼容）。

- Key 由 `apihub.keys` 加载（`DEEPSEEK_API_KEY` / `$KEY_DIR/DS-Token.txt`）；
- 只做补全调用：不注入系统提示、不保存 prompt 正文；
- 审计记录 model / tokens / HTTP 状态，不含 Key 与 prompt。
"""

from __future__ import annotations

import json
import urllib.error
from urllib import request as _request

from .audit import AuditLog, now_ms
from .errors import ApiHubError
from .keys import load_key

BASE_URL = "https://api.deepseek.com/v1/chat/completions"
TIMEOUT = 120


def _audit(**kwargs) -> None:
    try:
        AuditLog().append(provider="deepseek", **kwargs)
    except OSError:
        pass


def chat(messages: list[dict], *, model: str = "deepseek-chat",
         max_tokens: int = 2048, temperature: float = 0.2,
         json_mode: bool = False, timeout: int = TIMEOUT) -> dict:
    """调用 chat/completions；返回 {content, usage, model, request_id}。"""
    if not isinstance(messages, list) or not messages:
        raise ApiHubError("messages 不能为空", provider="deepseek")
    payload: dict = {
        "model": model,
        "messages": messages,
        "max_tokens": int(max_tokens),
        "temperature": float(temperature),
        "stream": False,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = _request.Request(
        BASE_URL,
        data=data,
        headers={
            "Authorization": f"Bearer {load_key('deepseek')}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    started = now_ms()
    status: int | None = None
    try:
        with _request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            status = resp.getcode()
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        status = exc.code
        raw = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        error_code = ""
        message = str(exc.reason)
        try:
            parsed = json.loads(raw)
            error = parsed.get("error") or {}
            error_code = str(error.get("code") or parsed.get("error_code") or "")
            message = str(error.get("message") or message)
        except (ValueError, TypeError):
            pass
        _audit(action="chat", endpoint="/chat/completions", http_status=status, ok=False,
               duration_ms=now_ms() - started, extra={"model": model}, error_code=error_code)
        raise ApiHubError(message, provider="deepseek", status=status, error_code=error_code) from None
    except urllib.error.URLError as exc:
        _audit(action="chat", endpoint="/chat/completions", ok=False,
               duration_ms=now_ms() - started, extra={"model": model}, error_code="NETWORK")
        raise ApiHubError(f"网络错误：{exc.reason}", provider="deepseek") from None
    try:
        body = json.loads(raw)
    except ValueError:
        raise ApiHubError("响应不是合法 JSON", provider="deepseek", status=status) from None
    choices = body.get("choices") or []
    if not choices:
        raise ApiHubError("响应缺少 choices", provider="deepseek", status=status)
    content = (choices[0].get("message") or {}).get("content") or ""
    usage = body.get("usage") or {}
    request_id = str(body.get("id") or "")
    _audit(action="chat", endpoint="/chat/completions", http_status=status, ok=True,
           duration_ms=now_ms() - started, extra={"model": str(body.get("model") or model)},
           tokens=int(usage.get("total_tokens") or 0), request_id=request_id)
    return {
        "content": content,
        "usage": usage,
        "model": body.get("model") or model,
        "request_id": request_id,
    }
