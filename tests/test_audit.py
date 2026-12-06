# -*- coding: utf-8 -*-
"""审计日志测试：白名单 extra、不含 Key、JSONL 追加。"""

from __future__ import annotations

import json

from apihub.audit import AuditLog


def test_append_and_tail(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append(provider="ffd", action="entitlement", endpoint="/api/v1/entitlement",
               http_status=200, duration_ms=12.34)
    log.append(provider="deepseek", action="chat", endpoint="/chat/completions",
               http_status=200, tokens=42, extra={"model": "deepseek-chat"})
    rows = log.tail(10)
    assert len(rows) == 2
    assert rows[0]["provider"] == "ffd" and rows[0]["http_status"] == 200
    assert rows[1]["tokens"] == 42
    assert rows[1]["extra"] == {"model": "deepseek-chat"}


def test_tail_skips_corrupt_lines(tmp_path):
    """坏行不能让整份审计读不出来（此前直接抛 JSONDecodeError）。"""
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append(provider="ffd", action="query", endpoint="/api/query", http_status=200)
    with (tmp_path / "audit.jsonl").open("a", encoding="utf-8") as fh:
        fh.write('{"provider": "ffd", "act')
    rows = log.tail(10)
    assert len(rows) == 1
    assert rows[0]["provider"] == "ffd"


def test_tail_zero_returns_no_rows(tmp_path):
    """tail(0) 表示不要行，不该把整份文件都返回。"""
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append(provider="ffd", action="query", endpoint="/api/query", http_status=200)
    assert log.tail(0) == []


def test_extra_whitelist_drops_secrets(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append(provider="ffd", action="query", endpoint="/api/query",
               extra={"model": "m", "api_key": "SECRET-SHOULD-NOT-APPEAR", "authorization": "Bearer x"})
    text = (tmp_path / "audit.jsonl").read_text(encoding="utf-8")
    assert "SECRET-SHOULD-NOT-APPEAR" not in text
    assert "authorization" not in text
    row = json.loads(text.splitlines()[0])
    assert row["extra"] == {"model": "m"}
