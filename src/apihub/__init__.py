# -*- coding: utf-8 -*-
r"""本地 API 调用引擎（api-hub）：统一 Key 加载 + 调用 + 审计。

目的：把「临时写脚本调 API」收敛为一处：Key 只从环境变量 / `$KEY_DIR/` 读取，
绝不打印、绝不入库；每次调用写审计（不含 Key、不含 prompt 正文），便于对账与复现。

Provider 清单见 `providers.py`（LLM：DeepSeek/DashScope/智谱；数据：FFD/Tushare；
代码托管：Gitee/GitHub；DOI：Zenodo；登录型：CSDN/科学网/北大法宝/ORCID 等不纳入 Key 引擎）。

红线（任何调用方都适用）：
1. 不打印/不记录完整 Key；错误消息只含 provider 名与错误码；
2. 不把 Key 写进仓库、日志、派单、提示词、截图；
3. 不猜测未公开接口；错误按 error_code 原样上报；
4. FFD 数据仅供参考，不构成投资建议；本仓不生成买卖/价位建议。
"""

from .audit import AuditLog, default_audit_path
from .errors import ApiHubError, KeyMissingError
from .keys import KEY_SPECS, key_status, load_key, mask
from .providers import PROVIDERS, list_providers
from . import deepseek, ffd, generic, llm, tushare

__version__ = "0.2.0"
__all__ = [
    "ApiHubError",
    "AuditLog",
    "KEY_SPECS",
    "KeyMissingError",
    "PROVIDERS",
    "__version__",
    "deepseek",
    "default_audit_path",
    "ffd",
    "generic",
    "key_status",
    "list_providers",
    "llm",
    "load_key",
    "mask",
    "tushare",
]
