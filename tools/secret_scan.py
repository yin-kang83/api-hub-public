# -*- coding: utf-8 -*-
"""提交前密钥扫描：阻止真实 Key 进入仓库。

两种检测（任一命中 → exit 1）：
1. **精确匹配**：从 `$KEY_DIR/`（经 providers 注册表）读出真实 Key，扫描 staged 文件内容；
2. **形态匹配**：常见 Key 前缀 + 长度（sk-/ghp_/ck_/ffd-/ZBMK…），allowlist 放行测试假 Key。

用法：
    python tools/secret_scan.py --staged     # 推荐（pre-commit 钩子调用）
    python tools/secret_scan.py --all        # 扫描工作区已跟踪文件
    python tools/secret_scan.py --paths a.py b.md

不打印 Key 明文；命中只显示 file:line + provider/模式 + 掩码。
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

#: git 可执行文件（本机 git 不在 PATH 时回退到固定路径）
_GIT_FALLBACKS = (
    Path(r"D:	ools\git\cmd\git.exe"),
    Path("/usr/bin/git"),
    Path("/usr/local/bin/git"),
)
GIT = shutil.which("git") or next(
    (str(p) for p in _GIT_FALLBACKS if p.is_file()),
    "git",
)

#: 测试用假 Key（allowlist；不得包含任何真实 Key）
ALLOWLIST = {
    "sk-" + "x" * 24,
    "sk-test-not-real",
    "token-not-real",
    "ffd_testkey1234567890",
    "ffd_fromfile1234567890",
    "SECRET-SHOULD-NOT-APPEAR",
}

#: 形态模式（真实 Key 常见前缀）
PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
    re.compile(r"ck_[A-Za-z0-9]{20,}"),
    re.compile(r"ffd-[A-Za-z0-9]{20,}"),
    re.compile(r"ZBMK[A-Za-z0-9]{20,}"),
    re.compile(r"[0-9a-f]{56,64}"),  # Tushare token 形态（较长，降低哈希误报）
]

SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif", ".pdf", ".docx", ".xlsx", ".zip",
                 ".mp4", ".woff", ".ttf"}


def _mask(value: str) -> str:
    return f"{value[:4]}…{value[-4:]}（len={len(value)}）" if len(value) > 8 else "***"


def real_keys() -> dict[str, str]:
    """从 providers 注册表读取真实 Key（只内存使用，不打印）。"""
    keys: dict[str, str] = {}
    try:
        from apihub.keys import load_key
        from apihub.providers import PROVIDERS
    except Exception:  # noqa: BLE001 - 环境缺包时退化为仅形态扫描
        return keys
    for pid, spec in PROVIDERS.items():
        if spec.get("status") not in ("ready", "planned"):
            continue
        try:
            keys[pid] = load_key(pid)
        except Exception:  # noqa: BLE001
            continue
    return keys


def _git(args: list[str]) -> str:
    return subprocess.run([GIT, *args], cwd=ROOT, capture_output=True, text=True,
                          encoding="utf-8", errors="replace").stdout


def staged_files() -> list[Path]:
    out = _git(["diff", "--cached", "--name-only", "--diff-filter=ACM"])
    return [ROOT / line.strip() for line in out.splitlines() if line.strip()]


def all_tracked_files() -> list[Path]:
    out = _git(["ls-files"])
    return [ROOT / line.strip() for line in out.splitlines() if line.strip()]


def scan(paths: list[Path], keys: dict[str, str]) -> list[str]:
    findings: list[str] = []
    for path in paths:
        if not path.is_file() or path.suffix.lower() in SKIP_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if any(fake in line for fake in ALLOWLIST):
                continue
            for provider, key in keys.items():
                if key and len(key) >= 8 and key in line:
                    findings.append(
                        f"{path.relative_to(ROOT)}:{lineno} 疑似真实 Key（provider={provider}，"
                        f"{_mask(key)}）——禁止提交")
            for pattern in PATTERNS:
                for match in pattern.finditer(line):
                    token = match.group(0)
                    if token in ALLOWLIST:
                        continue
                    findings.append(f"{path.relative_to(ROOT)}:{lineno} 疑似 Key 形态（{_mask(token)}）")
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="提交前密钥扫描")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--staged", action="store_true", help="扫描 git staged 文件（默认）")
    group.add_argument("--all", action="store_true", help="扫描全部已跟踪文件")
    parser.add_argument("--paths", nargs="*", default=None, help="指定文件")
    args = parser.parse_args()
    if args.paths:
        paths = [Path(p) if Path(p).is_absolute() else ROOT / p for p in args.paths]
    elif args.all:
        paths = all_tracked_files()
    else:
        paths = staged_files()
    keys = real_keys()
    findings = scan(paths, keys)
    if findings:
        print("[BLOCKED] 密钥扫描未通过（禁止提交）：", file=sys.stderr)
        for item in findings[:30]:
            print("  -", item, file=sys.stderr)
        print(f"  共 {len(findings)} 处；如为测试假 Key，请加入 allowlist 后再提交", file=sys.stderr)
        return 1
    print(f"[OK] 密钥扫描通过：{len(paths)} 个文件，0 命中"
          f"（已加载 {len(keys)} 个真实 Key 做精确比对）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
