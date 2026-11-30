# -*- coding: utf-8 -*-
"""通用 HTTP 适配器测试（离线 mock；不发起真实请求）。"""

from __future__ import annotations

import io
import json
import urllib.error

import pytest

from apihub import generic
from apihub.errors import ApiHubError


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200):
        self._body = body
        self._status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def getcode(self):
        return self._status

    def read(self):
        return self._body


def _patch(monkeypatch, tmp_path):
    monkeypatch.setattr(generic, "load_key", lambda provider: "token-not-real")
    monkeypatch.setenv("API_HUB_AUDIT", str(tmp_path / "audit.jsonl"))


def test_bearer_auth_header(monkeypatch, tmp_path):
    _patch(monkeypatch, tmp_path)
    captured = {}

    def fake_urlopen(req, timeout=30):
        captured["auth"] = req.get_header("Authorization")
        captured["url"] = req.full_url
        return FakeResponse(b'{"login":"demo"}')

    monkeypatch.setattr(generic._request, "urlopen", fake_urlopen)
    result = generic.get_json("github", "/user")
    assert result["status"] == 200 and result["body"]["login"] == "demo"
    assert captured["auth"] == "Bearer token-not-real"


def test_query_param_auth(monkeypatch, tmp_path):
    _patch(monkeypatch, tmp_path)
    captured = {}

    def fake_urlopen(req, timeout=30):
        captured["url"] = req.full_url
        return FakeResponse(b'{"id":"u"}')

    monkeypatch.setattr(generic._request, "urlopen", fake_urlopen)
    generic.get_json("gitee", "/api/v5/user")
    assert "access_token=token-not-real" in captured["url"]


def test_body_token(monkeypatch, tmp_path):
    _patch(monkeypatch, tmp_path)
    captured = {}

    def fake_urlopen(req, timeout=30):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse(b'{"code":0,"data":{"fields":[],"items":[]}}')

    monkeypatch.setattr(generic._request, "urlopen", fake_urlopen)
    result = generic.post_json("tushare", "/", json_body={"api_name": "trade_cal", "params": {}})
    assert captured["body"]["token"] == "token-not-real"
    assert result["body"]["code"] == 0


def test_login_only_rejected(monkeypatch, tmp_path):
    _patch(monkeypatch, tmp_path)
    with pytest.raises(ApiHubError) as excinfo:
        generic.get_json("csdn", "/x")
    assert "登录/Cookie" in str(excinfo.value)


def test_unknown_provider_rejected(monkeypatch, tmp_path):
    _patch(monkeypatch, tmp_path)
    with pytest.raises(ApiHubError):
        generic.get_json("legacy_upstream", "/x")


def test_http_error_maps_code(monkeypatch, tmp_path):
    _patch(monkeypatch, tmp_path)

    def fake_urlopen(req, timeout=30):
        raise urllib.error.HTTPError(req.full_url, 401, "Unauthorized", {},
                                     io.BytesIO(json.dumps({"error_code": "API_KEY_INVALID"}).encode()))

    monkeypatch.setattr(generic._request, "urlopen", fake_urlopen)
    with pytest.raises(ApiHubError) as excinfo:
        generic.get_json("gitee", "/api/v5/user")
    assert excinfo.value.status == 401 and excinfo.value.error_code == "API_KEY_INVALID"
