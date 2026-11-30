# -*- coding: utf-8 -*-
"""FFD 客户端测试（全部离线 mock；不消耗数据点）。"""

from __future__ import annotations

import io
import json
import urllib.error

import pytest

from apihub import ffd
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


def _patch_key(monkeypatch):
    monkeypatch.setattr(ffd, "load_key", lambda provider: "test-key-not-real")


def test_entitlement_ok(monkeypatch, tmp_path):
    _patch_key(monkeypatch)
    monkeypatch.setenv("API_HUB_AUDIT", str(tmp_path / "audit.jsonl"))
    captured = {}

    def fake_urlopen(req, timeout=30):
        captured["url"] = req.full_url
        captured["auth"] = req.get_header("Authorization")
        return FakeResponse(b'{"data":{"plan":"trial","schema_version":"2.1"}}')

    monkeypatch.setattr(ffd._request, "urlopen", fake_urlopen)
    result = ffd.entitlement()
    assert result["status"] == 200
    assert result["body"]["data"]["plan"] == "trial"
    assert captured["url"] == "https://ffd.findesk.cn/api/v1/entitlement"
    assert captured["auth"] == "Bearer test-key-not-real"
    audit_text = (tmp_path / "audit.jsonl").read_text(encoding="utf-8")
    assert "entitlement" in audit_text and "test-key-not-real" not in audit_text


def test_query_builds_body_and_points(monkeypatch, tmp_path):
    _patch_key(monkeypatch)
    monkeypatch.setenv("API_HUB_AUDIT", str(tmp_path / "audit.jsonl"))
    captured = {}

    def fake_urlopen(req, timeout=30):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse(b'{"data":{"rows":[]},"customer_billed_points":1}')

    monkeypatch.setattr(ffd._request, "urlopen", fake_urlopen)
    result = ffd.query("history", codes="600519.SH", indicators="close")
    assert captured["body"]["function"] == "history"
    assert captured["body"]["codes"] == "600519.SH"
    assert result["points"] == 1.0
    audit_lines = (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()
    assert any('"points": 1.0' in line for line in audit_lines)


def test_http_error_maps_error_code(monkeypatch, tmp_path):
    _patch_key(monkeypatch)
    monkeypatch.setenv("API_HUB_AUDIT", str(tmp_path / "audit.jsonl"))

    def fake_urlopen(req, timeout=30):
        raise urllib.error.HTTPError(
            req.full_url, 401, "Unauthorized", {},
            io.BytesIO(json.dumps({"error_code": "API_KEY_INVALID", "message": "bad key"}).encode()),
        )

    monkeypatch.setattr(ffd._request, "urlopen", fake_urlopen)
    with pytest.raises(ApiHubError) as excinfo:
        ffd.entitlement()
    assert excinfo.value.status == 401
    assert excinfo.value.error_code == "API_KEY_INVALID"
    audit_text = (tmp_path / "audit.jsonl").read_text(encoding="utf-8")
    assert "API_KEY_INVALID" in audit_text


def test_network_error(monkeypatch, tmp_path):
    _patch_key(monkeypatch)
    monkeypatch.setenv("API_HUB_AUDIT", str(tmp_path / "audit.jsonl"))

    def fake_urlopen(req, timeout=30):
        raise urllib.error.URLError("dns fail")

    monkeypatch.setattr(ffd._request, "urlopen", fake_urlopen)
    with pytest.raises(ApiHubError) as excinfo:
        ffd.entitlement()
    assert "网络错误" in str(excinfo.value)
