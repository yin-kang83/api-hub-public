# -*- coding: utf-8 -*-
"""Key 加载与脱敏（统一从 providers.py 注册表读取）。

加载顺序（每个 provider）：
1. 环境变量（主变量，其次备选变量）；
2. 环境变量指定的文件（`<PROVIDER>_KEY_FILE`）；
3. 约定回退文件（如 FFD → `$KEY_DIR/Findesk.txt`、DeepSeek → `$KEY_DIR/DS-Token.txt`）。

文件提取两种形态（按顺序）：
- 「Key 字段 + 引号值」：`Key = "..."/"Key: "..."`（Findesk.txt 的实际格式，与 ffd_client.py 一致）；
- 直接正则（`ffd...` / `sk-...` / 长串）。

纪律：只按正则提取，**不打印文件内容**；Findesk.txt 第一行是账号密码，禁止整读回显；
返回的 Key 只交给请求头，不进入日志/审计/异常；`key_status()` 只返回掩码与长度。
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from .errors import KeyMissingError
from .providers import PROVIDERS as _REGISTRY

#: 向后兼容：provider → key 规格（旧代码/测试用）
KEY_SPECS: dict[str, dict] = {pid: dict(spec.get("key") or {}) for pid, spec in _REGISTRY.items()}
PROVIDERS = KEY_SPECS  # 兼容别名


def mask(key: str) -> str:
    """掩码展示：前 4 + 后 4 + 长度；空值不展示内容。"""
    if not key:
        return "(空)"
    if len(key) <= 8:
        return f"***（len={len(key)}）"
    return f"{key[:4]}…{key[-4:]}（len={len(key)}）"


def _extract(path: Path, spec: dict) -> str | None:
    try:
        text = path.read_text(encoding="utf-8-sig", errors="ignore")
    except OSError:
        return None
    # 1) 「Key 字段 + 引号值」形态（Findesk.txt 实际格式）
    file_regex = spec.get("file_regex")
    if file_regex:
        match = file_regex.search(text)
        if match:
            value = (match.group(1) if match.groups() else match.group(0)).strip()
            if value:
                return value
    # 2) 直接正则形态
    token_regex = spec.get("token_regex") or spec.get("regex")
    if token_regex:
        match = token_regex.search(text)
        if match:
            return match.group(0)
    return None


def load_key(provider: str) -> str:
    """加载 Key；找不到 → KeyMissingError（只列尝试路径，不打印内容）。"""
    spec = KEY_SPECS.get(provider)
    if not spec:
        raise KeyMissingError(provider, [f"未知 provider（支持 {sorted(KEY_SPECS)}）"])
    attempts: list[str] = []
    for env_name in spec.get("env") or ():
        attempts.append(f"环境变量 {env_name}")
        val = os.environ.get(env_name, "").strip()
        if val:
            return val
    candidates: list[Path] = []
    file_env = spec.get("file_env")
    if file_env:
        override = os.environ.get(file_env, "").strip()
        if override:
            candidates.append(Path(override))
            attempts.append(f"环境变量 {file_env} 指向的文件")
    for raw in spec.get("files") or ():
        path = Path(raw)
        candidates.append(path)
        attempts.append(f"文件 {path}")
    for path in candidates:
        if not path.is_file():
            continue
        key = _extract(path, spec)
        if key:
            return key
    raise KeyMissingError(provider, attempts)


def key_status() -> list[dict]:
    """自检用：每个 provider 是否可用 + 掩码（不返回值本身）。

    登录型/未知型 provider 标 `skipped`（不加载密码、不探测）。
    """
    from .providers import PROVIDERS as registry

    rows = []
    for provider, spec in registry.items():
        status = spec.get("status")
        if status in ("login_only", "unknown"):
            rows.append({"provider": provider, "found": None,
                         "key": "", "skipped": status})
            continue
        try:
            key = load_key(provider)
            rows.append({"provider": provider, "found": True, "key": mask(key),
                         "skipped": ""})
        except KeyMissingError:
            rows.append({"provider": provider, "found": False, "key": "",
                         "skipped": ""})
    return rows
