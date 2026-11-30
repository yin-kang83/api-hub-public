# -*- coding: utf-8 -*-
"""Key 加载/掩码测试（不读取真实凭据）。"""

from __future__ import annotations

import json

import pytest

from apihub import keys
from apihub.errors import KeyMissingError


def test_env_direct(monkeypatch):
    monkeypatch.setenv("FFD_API_KEY", "ffd_testkey1234567890")
    assert keys.load_key("ffd") == "ffd_testkey1234567890"


def test_file_key_field_format(monkeypatch, tmp_path):
    key_file = tmp_path / "Findesk.txt"
    key_file.write_text('账号：demo\nKey = "ffd_fromfile1234567890"\n', encoding="utf-8")
    monkeypatch.delenv("FFD_API_KEY", raising=False)
    monkeypatch.setenv("FFD_KEY_FILE", str(key_file))
    assert keys.load_key("ffd") == "ffd_fromfile1234567890"


def test_file_direct_regex_format(monkeypatch, tmp_path):
    key_file = tmp_path / "deepseek.txt"
    key_file.write_text("sk-testkey1234567890abcdef\n", encoding="utf-8")
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    monkeypatch.delenv("DS_API_KEY", raising=False)
    monkeypatch.setenv("DS_KEY_FILE", str(key_file))
    assert keys.load_key("deepseek") == "sk-testkey1234567890abcdef"


def test_missing_raises_without_file_contents(monkeypatch):
    monkeypatch.delenv("FFD_API_KEY", raising=False)
    monkeypatch.delenv("FFD_KEY_FILE", raising=False)
    monkeypatch.setitem(keys.KEY_SPECS, "ffd", {**keys.KEY_SPECS["ffd"], "files": ()})
    with pytest.raises(KeyMissingError) as excinfo:
        keys.load_key("ffd")
    text = str(excinfo.value)
    assert "ffd" in text and "环境变量 FFD_API_KEY" in text


def test_mask_and_status_do_not_leak(monkeypatch):
    monkeypatch.setenv("FFD_API_KEY", "ffd_testkey1234567890")
    masked = keys.mask("ffd_testkey1234567890")
    assert masked.startswith("ffd_") and "testkey" not in masked and "len=" in masked
    rows = keys.key_status()
    payload = json.dumps(rows, ensure_ascii=False)
    assert "ffd_testkey1234567890" not in payload
    assert any(row["provider"] == "ffd" and row["found"] for row in rows)
