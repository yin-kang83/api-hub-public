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


def test_extra_whitelist_drops_secrets(tmp_path):
    log = AuditLog(tmp_path / "audit.jsonl")
    log.append(provider="ffd", action="query", endpoint="/api/query",
               extra={"model": "m", "api_key": "SECRET-SHOULD-NOT-APPEAR", "authorization": "Bearer x"})
    text = (tmp_path / "audit.jsonl").read_text(encoding="utf-8")
    assert "SECRET-SHOULD-NOT-APPEAR" not in text
    assert "authorization" not in text
    row = json.loads(text.splitlines()[0])
    assert row["extra"] == {"model": "m"}
