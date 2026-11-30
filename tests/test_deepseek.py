# -*- coding: utf-8 -*-
"""DeepSeek 客户端测试（离线 mock；不消耗 token）。"""

from __future__ import annotations

import io
import json
import urllib.error

import pytest

from apihub import deepseek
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
    monkeypatch.setattr(deepseek, "load_key", lambda provider: "sk-test-not-real")


def test_chat_ok(monkeypatch, tmp_path):
    _patch_key(monkeypatch)
    monkeypatch.setenv("API_HUB_AUDIT", str(tmp_path / "audit.jsonl"))
    captured = {}

    def fake_urlopen(req, timeout=120):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse(json.dumps({
            "id": "req-001",
            "model": "deepseek-chat",
            "choices": [{"message": {"content": "你好"}}],
            "usage": {"total_tokens": 12},
        }).encode())

    monkeypatch.setattr(deepseek._request, "urlopen", fake_urlopen)
    result = deepseek.chat([{"role": "user", "content": "hi"}], max_tokens=64)
    assert result["content"] == "你好"
    assert result["usage"]["total_tokens"] == 12
    assert captured["body"]["model"] == "deepseek-chat"
    assert captured["body"]["max_tokens"] == 64
    audit_text = (tmp_path / "audit.jsonl").read_text(encoding="utf-8")
    assert "sk-test-not-real" not in audit_text and '"tokens": 12' in audit_text


def test_chat_json_mode(monkeypatch, tmp_path):
    _patch_key(monkeypatch)
    monkeypatch.setenv("API_HUB_AUDIT", str(tmp_path / "audit.jsonl"))
    captured = {}

    def fake_urlopen(req, timeout=120):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse(json.dumps({
            "id": "r", "model": "deepseek-chat",
            "choices": [{"message": {"content": "{}"}}],
            "usage": {"total_tokens": 1},
        }).encode())

    monkeypatch.setattr(deepseek._request, "urlopen", fake_urlopen)
    deepseek.chat([{"role": "user", "content": "输出 JSON"}], json_mode=True)
    assert captured["body"]["response_format"] == {"type": "json_object"}


def test_chat_http_error(monkeypatch, tmp_path):
    _patch_key(monkeypatch)
    monkeypatch.setenv("API_HUB_AUDIT", str(tmp_path / "audit.jsonl"))

    def fake_urlopen(req, timeout=120):
        raise urllib.error.HTTPError(
            req.full_url, 429, "Too Many Requests", {},
            io.BytesIO(json.dumps({"error": {"code": "rate_limit", "message": "slow down"}}).encode()),
        )

    monkeypatch.setattr(deepseek._request, "urlopen", fake_urlopen)
    with pytest.raises(ApiHubError) as excinfo:
        deepseek.chat([{"role": "user", "content": "hi"}])
    assert excinfo.value.status == 429
    assert excinfo.value.error_code == "rate_limit"


def test_chat_rejects_empty_messages():
    with pytest.raises(ApiHubError):
        deepseek.chat([])
