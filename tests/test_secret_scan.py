# -*- coding: utf-8 -*-
"""tools/secret_scan.py 可导入 + git 可执行文件可定位。

回归：此前 GIT 写成 shutil.which("git") if c.is_file()，
其中 c 从未定义且括号多一层，整个模块 SyntaxError: unmatched ')' ——
仓库自带的提交前密钥扫描器在提交前根本跑不起来。
"""
from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "tools" / "secret_scan.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("secret_scan", MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_secret_scan_module_is_importable():
    """模块能被解析（此前 SyntaxError: unmatched ')'）。"""
    module = _load_module()
    assert isinstance(module.GIT, str)
    assert module.GIT


def test_git_command_resolves_to_a_usable_path():
    """GIT 必须指向真实可用的 git，而不是未定义变量拼出来的垃圾路径。"""
    module = _load_module()
    found = shutil.which("git")
    if found:
        assert module.GIT == found
    assert module.GIT == "git" or Path(module.GIT).is_file()
