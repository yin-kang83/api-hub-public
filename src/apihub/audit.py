# -*- coding: utf-8 -*-
"""调用审计：JSONL 追加（不含 Key、不含 prompt 正文）。

默认路径：环境变量 `API_HUB_AUDIT` 或仓库 `var/audit.jsonl`（已 gitignore）。
每条：ts_utc / provider / action / endpoint / http_status / ok / duration_ms /
points / tokens / error_code / request_id / extra（仅白名单字段，如 model）。
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_AUDIT = Path(__file__).resolve().parents[2] / "var" / "audit.jsonl"

#: extra 的白名单键（防止误把 Key/正文写进审计）
EXTRA_ALLOWLIST = {"model", "function", "codes", "period", "prompt_chars"}


def default_audit_path() -> Path:
    env = os.environ.get("API_HUB_AUDIT", "").strip()
    return Path(env) if env else DEFAULT_AUDIT


class AuditLog:
    """追加式审计日志；失败不阻断主调用（调用方自行决定是否告警）。"""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else default_audit_path()

    def append(self, *, provider: str, action: str, endpoint: str,
               http_status: int | None = None, ok: bool = True,
               duration_ms: float | None = None, points: float | None = None,
               tokens: int | None = None, error_code: str = "",
               request_id: str = "", extra: dict[str, Any] | None = None) -> None:
        entry: dict[str, Any] = {
            "ts_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "provider": provider,
            "action": action,
            "endpoint": endpoint,
            "http_status": http_status,
            "ok": bool(ok),
            "duration_ms": round(duration_ms, 1) if duration_ms is not None else None,
            "points": points,
            "tokens": tokens,
            "error_code": error_code,
            "request_id": request_id,
        }
        if extra:
            entry["extra"] = {k: v for k, v in extra.items() if k in EXTRA_ALLOWLIST}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def tail(self, n: int = 20) -> list[dict]:
        if not self.path.is_file():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()[-n:]
        return [json.loads(line) for line in lines if line.strip()]


def now_ms() -> float:
    return time.perf_counter() * 1000.0
