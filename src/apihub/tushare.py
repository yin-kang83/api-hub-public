# -*- coding: utf-8 -*-
"""Tushare Pro 客户端（POST 统一入口，token 在请求体）。"""

from __future__ import annotations

from .errors import ApiHubError
from .generic import http_request
from .providers import PROVIDERS

PATH = "/"


def query(api_name: str, *, params: dict | None = None, fields: str = "") -> dict:
    """调用 Tushare 接口：返回 {status, fields, items, has_more}（原样转成 dict）。"""
    if not api_name:
        raise ApiHubError("api_name 不能为空", provider="tushare")
    spec = PROVIDERS["tushare"]
    payload = {
        "api_name": str(api_name),
        "params": params or {},
        "fields": fields,
    }
    import json
    status, raw = http_request("tushare", "POST", spec.get("query_path") or PATH,
                               json_body=payload)
    try:
        body = json.loads(raw) if raw else {}
    except ValueError:
        raise ApiHubError("响应不是合法 JSON", provider="tushare", status=status) from None
    code = body.get("code")
    if code not in (0, "0", None):
        raise ApiHubError(str(body.get("msg") or "Tushare 返回错误"),
                          provider="tushare", status=status, error_code=str(code))
    data = body.get("data") or {}
    return {
        "status": status,
        "fields": data.get("fields") or [],
        "items": data.get("items") or [],
        "has_more": data.get("has_more", False),
        "raw_code": code,
    }
