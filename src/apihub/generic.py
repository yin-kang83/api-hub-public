# -*- coding: utf-8 -*-
"""通用 HTTP 调用（按 provider 声明注入鉴权 + 审计）。

支持鉴权方式（providers.py `auth` 字段）：
- `bearer`：Authorization: Bearer <key>
- `header`：自定义请求头（`header_name`，默认 X-API-Key）
- `query`：URL 查询参数（`query_param`，如 access_token）
- `body`：请求体字段（`body_token_field`，如 Tushare 的 token）
- `none`：匿名（如 Zenodo 公开 records）

错误：HTTP 错误 → ApiHubError（携带 provider/status/error_code）；网络错误 → 网络异常包装。
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
from typing import Any, Mapping
from urllib import request as _request

from .audit import AuditLog, now_ms
from .errors import ApiHubError
from .keys import load_key
from .providers import PROVIDERS

TIMEOUT = 30


def _audit(**kwargs) -> None:
    try:
        AuditLog().append(**kwargs)
    except OSError:
        pass


def _error_code(raw: str) -> tuple[str, str]:
    try:
        parsed = json.loads(raw) if raw else {}
    except ValueError:
        return "", ""
    for key in ("error_code", "code", "error"):
        val = parsed.get(key)
        if isinstance(val, str) and val:
            return val, str(parsed.get("message") or parsed.get("error_description") or "")
        if isinstance(val, Mapping):
            code = val.get("code") or val.get("type") or ""
            msg = val.get("message") or ""
            if code or msg:
                return str(code), str(msg)
    return "", ""


def http_request(provider: str, method: str, path: str, *,
                 params: Mapping[str, Any] | None = None,
                 json_body: Mapping[str, Any] | None = None,
                 headers: Mapping[str, str] | None = None,
                 timeout: int = TIMEOUT) -> tuple[int, str]:
    """按 provider 配置发起请求；返回 (http_status, body_text)。"""
    spec = PROVIDERS.get(provider)
    if not spec:
        raise ApiHubError(f"未知 provider：{provider}", provider=provider)
    status = spec.get("status")
    if status == "login_only":
        raise ApiHubError("该 provider 为登录/Cookie 型，不在 Key 引擎内调用", provider=provider)
    if status == "unknown":
        raise ApiHubError("该 provider 服务地址/用途未确认，禁止探测", provider=provider)
    base = str(spec.get("base_url") or "").rstrip("/")
    if not base:
        raise ApiHubError("provider 缺少 base_url", provider=provider)
    url = base + path
    auth = spec.get("auth")
    header_map = {"Accept": "application/json"}
    if headers:
        header_map.update({str(k): str(v) for k, v in headers.items()})
    if auth != "none":
        token = load_key(provider)
        if auth == "bearer":
            header_map["Authorization"] = f"Bearer {token}"
        elif auth == "header":
            header_map[str(spec.get("header_name") or "X-API-Key")] = token
        elif auth == "query":
            query = dict(params or {})
            query[str(spec.get("query_param") or "access_token")] = token
            params = query
        elif auth == "body":
            body = dict(json_body or {})
            body[str(spec.get("body_token_field") or "token")] = token
            json_body = body
        else:
            raise ApiHubError(f"不支持的 auth 方式：{auth}", provider=provider)
    if params:
        qs = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        url += ("&" if "?" in url else "?") + qs
    data = None
    if json_body is not None:
        data = json.dumps(json_body, ensure_ascii=False).encode("utf-8")
        header_map["Content-Type"] = "application/json"
    req = _request.Request(url, data=data, headers=header_map, method=method.upper())
    started = now_ms()
    try:
        with _request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - provider 白名单域名
            http_status = resp.getcode()
            raw = resp.read().decode("utf-8", errors="replace")
        _audit(provider=provider, action=f"{method.upper()} {path}",
               endpoint=path, http_status=http_status, ok=True,
               duration_ms=now_ms() - started)
        return http_status, raw
    except urllib.error.HTTPError as exc:
        http_status = exc.code
        raw = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        code, message = _error_code(raw)
        _audit(provider=provider, action=f"{method.upper()} {path}",
               endpoint=path, http_status=http_status, ok=False,
               duration_ms=now_ms() - started, error_code=code)
        raise ApiHubError(message or str(exc.reason), provider=provider,
                          status=http_status, error_code=code) from None
    except urllib.error.URLError as exc:
        _audit(provider=provider, action=f"{method.upper()} {path}",
               endpoint=path, ok=False, duration_ms=now_ms() - started,
               error_code="NETWORK")
        raise ApiHubError(f"网络错误：{exc.reason}", provider=provider) from None


def get_json(provider: str, path: str, **kwargs) -> dict:
    status, raw = http_request(provider, "GET", path, **kwargs)
    try:
        return {"status": status, "body": json.loads(raw) if raw else {}}
    except ValueError:
        raise ApiHubError("响应不是合法 JSON", provider=provider, status=status) from None


def post_json(provider: str, path: str, **kwargs) -> dict:
    status, raw = http_request(provider, "POST", path, **kwargs)
    try:
        return {"status": status, "body": json.loads(raw) if raw else {}}
    except ValueError:
        raise ApiHubError("响应不是合法 JSON", provider=provider, status=status) from None
