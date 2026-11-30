# -*- coding: utf-8 -*-
"""FFD 金融数据客户端（v0.1）。

- 鉴权：`Authorization: Bearer <API Key>`（Key 由 `apihub.keys` 加载，绝不打印）；
- `entitlement()`：零数据点，建议批量任务前后各跑一次；
- `query(function, **params)`：统一查询；按数据点计费（各池独立、不可互换）；
- 错误按 `error_code` 原样上报（不猜未公开接口、不改口径、不补零）。

官方文档：https://ffd.findesk.cn/api-docs
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
from urllib import request as _request

from .audit import AuditLog, now_ms
from .errors import ApiHubError
from .keys import load_key

BASE_URL = "https://ffd.findesk.cn"
TIMEOUT = 30


def _audit(**kwargs) -> None:
    try:
        AuditLog().append(provider="ffd", **kwargs)
    except OSError:
        pass  # 审计失败不阻断主调用（调用方可用 --audit 检查）


def _points_of(body: dict) -> float | None:
    """在响应里递归找单次实际扣点字段（quota_used / customer_billed_points）。"""
    for key in ("customer_billed_points", "quota_used", "delivered_points"):
        val = body.get(key)
        if isinstance(val, (int, float)):
            return float(val)
    for value in body.values():
        if isinstance(value, dict):
            found = _points_of(value)
            if found is not None:
                return found
    return None


def _http(method: str, path: str, *, payload: dict | None = None,
          action: str = "", full: bool = False) -> dict:
    url = BASE_URL + path
    if full:
        url += "?" + urllib.parse.urlencode({"full": 1})
    data = None
    headers = {
        "Authorization": f"Bearer {load_key('ffd')}",
        "Accept": "application/json",
    }
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = _request.Request(url, data=data, headers=headers, method=method.upper())
    started = now_ms()
    status: int | None = None
    try:
        with _request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310 - 固定 https 域名
            status = resp.getcode()
            raw = resp.read().decode("utf-8", errors="replace")
        _audit(action=action or path, endpoint=path, http_status=status, ok=True,
               duration_ms=now_ms() - started, points=None)
    except urllib.error.HTTPError as exc:
        status = exc.code
        raw = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        error_code = ""
        message = str(exc.reason)
        try:
            parsed = json.loads(raw)
            error_code = str(parsed.get("error_code") or parsed.get("code") or "")
            message = str(parsed.get("message") or parsed.get("error") or message)
        except (ValueError, TypeError):
            pass
        _audit(action=action or path, endpoint=path, http_status=status, ok=False,
               duration_ms=now_ms() - started, error_code=error_code)
        raise ApiHubError(message, provider="ffd", status=status, error_code=error_code) from None
    except urllib.error.URLError as exc:
        _audit(action=action or path, endpoint=path, ok=False,
               duration_ms=now_ms() - started, error_code="NETWORK")
        raise ApiHubError(f"网络错误：{exc.reason}", provider="ffd") from None
    try:
        body = json.loads(raw) if raw else {}
    except ValueError:
        raise ApiHubError("响应不是合法 JSON", provider="ffd", status=status) from None
    return {"status": status, "body": body}


def entitlement(full: bool = False) -> dict:
    """权益/额度查询（零数据点）。"""
    result = _http("GET", "/api/v1/entitlement", action="entitlement", full=full)
    return result


def query(function: str, **params) -> dict:
    """统一查询：POST /api/query，body = {"function": ..., ...params}。"""
    payload = {"function": str(function)}
    payload.update(params)
    started = now_ms()
    result = _http("POST", "/api/query", payload=payload, action=f"query:{function}")
    points = _points_of(result.get("body") or {})
    if points is not None:
        try:
            AuditLog().append(provider="ffd", action=f"query:{function}:points",
                              endpoint="/api/query", http_status=result["status"],
                              ok=True, points=points)
        except OSError:
            pass
    result["points"] = points
    result["duration_ms"] = round(now_ms() - started, 1)
    return result
