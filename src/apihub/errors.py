# -*- coding: utf-8 -*-
"""异常定义：错误消息绝不包含 Key 明文。"""

from __future__ import annotations


class ApiHubError(RuntimeError):
    """API 调用失败（HTTP 错误 / 业务 error_code）。"""

    def __init__(self, message: str, *, provider: str = "", status: int | None = None,
                 error_code: str = "") -> None:
        self.provider = provider
        self.status = status
        self.error_code = error_code
        detail = f"[{provider}] " if provider else ""
        if status is not None:
            detail += f"HTTP {status} "
        if error_code:
            detail += f"({error_code}) "
        super().__init__(detail + message)


class KeyMissingError(ApiHubError):
    """未找到 Key（只报告尝试过的环境变量/文件路径，不打印文件内容）。"""

    def __init__(self, provider: str, attempts: list[str]) -> None:
        super().__init__(
            f"未找到 {provider} 的 Key；已尝试：{'；'.join(attempts) or '（无配置）'}。"
            "请设置环境变量或把 Key 放入约定文件（本工具只按正则提取，不打印文件内容）",
            provider=provider,
        )
