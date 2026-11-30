# -*- coding: utf-8 -*-
"""Provider 注册表测试：清单完整、状态语义、不泄露 Key。"""

from __future__ import annotations

import json

from apihub import providers


def test_registry_has_expected_providers():
    expected = {"deepseek", "dashscope", "zhipu", "ffd", "tushare",
                "gitee", "github", "zenodo", "legacy_upstream",
                "csdn", "sciencenet", "pkulaw", "orcid", "email163"}
    assert expected <= set(providers.PROVIDERS)


def test_ready_providers_have_base_and_key_spec():
    for pid, spec in providers.PROVIDERS.items():
        if spec["status"] != "ready":
            continue
        assert spec.get("base_url"), pid
        key = spec.get("key") or {}
        assert key.get("env") or key.get("files"), pid


def test_login_only_not_loaded():
    for pid in ("csdn", "sciencenet", "pkulaw", "orcid"):
        assert providers.PROVIDERS[pid]["status"] == "login_only"


def test_unknown_provider_marked_unknown():
    assert providers.PROVIDERS["legacy_upstream"]["status"] == "unknown"
    assert providers.PROVIDERS["legacy_upstream"]["base_url"] == ""


def test_list_providers_has_no_secret_values():
    rows = providers.list_providers()
    payload = json.dumps(rows, ensure_ascii=False)
    # 清单里不应出现任何**真实形态的长 Key 串**（说明文字可提及前缀）
    import re as _re
    patterns = [r"sk-[A-Za-z0-9]{20,}", r"gh[pousr]_[A-Za-z0-9_]{20,}",
                r"ck_[A-Za-z0-9]{20,}", r"ffd-[A-Za-z0-9]{20,}"]
    for pat in patterns:
        assert not _re.search(pat, payload), pat
    assert any(row["provider"] == "ffd" for row in rows)
