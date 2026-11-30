# -*- coding: utf-8 -*-
"""Provider 注册表（声明式）：现有 Key/API 的统一清单。

每个 provider 说明：类别、鉴权方式、base URL、Key 来源、当前状态、测试端点。
新增服务只改本文件（+ 必要时在对应模块加便利函数），不要把 Key 写进来。

状态含义：
- `ready`：已实现适配器，可直接用；
- `planned`：已识别 Key/接口，适配器待做（如 SMTP）；
- `login_only`：无静态 API Key（账号/密码/Cookie/OAuth 登录），**不进 Key 引擎**；
- `unknown`：Key 存在但服务地址/用途不明（先不接，避免误调用）。
"""

from __future__ import annotations

import re

PROVIDERS: dict[str, dict] = {
    # ---------------- LLM（OpenAI 兼容） ----------------
    "deepseek": {
        "name": "DeepSeek",
        "category": "llm",
        "status": "ready",
        "auth": "bearer",
        "base_url": "https://api.deepseek.com",
        "chat_path": "/v1/chat/completions",
        "default_model": "deepseek-chat",
        "key": {
            "env": ("DEEPSEEK_API_KEY", "DS_API_KEY"),
            "file_env": "DS_KEY_FILE",
            "files": (),
            "file_regex": re.compile(r"sk-[A-Za-z0-9]{16,}"),
            "token_regex": re.compile(r"sk-[A-Za-z0-9]{16,}"),
        },
        "notes": "已在 math-gate/tax-domain 多处使用；OpenAI 兼容。",
    },
    "dashscope": {
        "name": "阿里云百炼 DashScope",
        "category": "llm",
        "status": "ready",
        "auth": "bearer",
        "base_url": "https://dashscope.aliyuncs.com",
        "chat_path": "/compatible-mode/v1/chat/completions",
        "default_model": "qwen-plus",
        "key": {
            "env": ("DASHSCOPE_API_KEY",),
            "file_env": "DASHSCOPE_KEY_FILE",
            "files": (),
            "file_regex": re.compile(r"sk-[A-Za-z0-9]{20,}"),
            "token_regex": re.compile(r"sk-[A-Za-z0-9]{20,}"),
        },
        "notes": "Qwen 系列；兼容模式 /compatible-mode/v1。",
    },
    "zhipu": {
        "name": "智谱 GLM",
        "category": "llm",
        "status": "ready",
        "auth": "bearer",
        "base_url": "https://open.bigmodel.cn",
        "chat_path": "/api/paas/v4/chat/completions",
        "default_model": "glm-4-flash",
        "key": {
            "env": ("ZHIPU_API_KEY", "GLM_API_KEY"),
            "file_env": "ZHIPU_KEY_FILE",
            "files": (),
            "file_regex": None,
            "token_regex": re.compile(r"[A-Za-z0-9_\-]{24,}(?:\.[A-Za-z0-9_\-]{8,})?"),
        },
        "notes": "GLM 系列；Key 形态为 id.secret 或长串（以文件实际为准，只做只读提取）。",
    },
    # ---------------- 数据 ----------------
    "ffd": {
        "name": "FFD 金融数据（Findesk）",
        "category": "data",
        "status": "ready",
        "auth": "bearer",
        "base_url": "https://ffd.findesk.cn",
        "test_path": "/api/v1/entitlement",
        "key": {
            "env": ("FFD_API_KEY",),
            "file_env": "FFD_KEY_FILE",
            "files": (),
            "file_regex": re.compile(r'Key[^"\r\n]*"([^"\r\n]+)"', re.IGNORECASE),
            "token_regex": re.compile(r"ffd[_-]?[A-Za-z0-9]{16,}", re.IGNORECASE),
        },
        "notes": "entitlement 0 数据点；query 按数据点计费（各池独立）。",
    },
    "tushare": {
        "name": "Tushare Pro",
        "category": "data",
        "status": "ready",
        "auth": "body",
        "base_url": "http://api.tushare.pro",
        "query_path": "/",
        "body_token_field": "token",
        "key": {
            "env": ("TUSHARE_TOKEN",),
            "file_env": "TUSHARE_KEY_FILE",
            "files": (),
            "file_regex": re.compile(r"[0-9a-f]{32,64}"),
            "token_regex": re.compile(r"[0-9a-f]{32,64}"),
        },
        "notes": "POST 统一入口，token 放在请求体；按用户积分/频次限制。",
    },
    # ---------------- 代码托管 ----------------
    "gitee": {
        "name": "Gitee",
        "category": "code",
        "status": "ready",
        "auth": "query",
        "base_url": "https://gitee.com",
        "query_param": "access_token",
        "test_path": "/api/v5/user",
        "key": {
            "env": ("GITEE_TOKEN",),
            "file_env": "GITEE_KEY_FILE",
            "files": (),
            "file_regex": re.compile(r"[0-9a-f]{20,64}"),
            "token_regex": re.compile(r"[0-9a-f]{20,64}"),
        },
        "notes": "REST v5；`access_token` 查询参数或 Authorization 均可，本适配器用查询参数（与既有脚本一致）。",
    },
    "github": {
        "name": "GitHub",
        "category": "code",
        "status": "ready",
        "auth": "bearer",
        "base_url": "https://api.github.com",
        "test_path": "/user",
        "key": {
            "env": ("GITHUB_TOKEN", "GH_TOKEN"),
            "file_env": "GITHUB_KEY_FILE",
            "files": (),
            "file_regex": re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
            "token_regex": re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
        },
        "notes": "网络到 github 不稳定（历史多次不可达）；调用失败按网络错误上报。",
    },
    # ---------------- 出版/DOI ----------------
    "zenodo": {
        "name": "Zenodo",
        "category": "doi",
        "status": "ready",
        "auth": "query",
        "base_url": "https://zenodo.org",
        "query_param": "access_token",
        "test_path": "/api/records?q=test&size=1",
        "key": {
            "env": ("ZENODO_TOKEN", "ZENODO_API_KEY"),
            "file_env": "ZENODO_KEY_FILE",
            "files": (),
            "file_regex": re.compile(r"[A-Za-z0-9]{20,80}"),
            "token_regex": re.compile(r"[A-Za-z0-9]{20,80}"),
        },
        "notes": "公开 records 查询不需要 Key；deposit 才用 token。已在论文 A/B 发布中使用。",
    },
    # ---------------- 未知/待确认 ----------------
    "legacy_upstream": {
        "name": "legacy-upstream（未知服务）",
        "category": "unknown",
        "status": "unknown",
        "auth": "bearer",
        "base_url": "",
        "key": {
            "env": ("WORKBUDDY_API_KEY",),
            "file_env": "WORKBUDDY_KEY_FILE",
            "files": (),
            "file_regex": re.compile(r"ck_[A-Za-z0-9]{20,}"),
            "token_regex": re.compile(r"ck_[A-Za-z0-9]{20,}"),
        },
        "notes": "Key 形如 ck_…；服务地址/用途未知，**不探测**，待用户确认后再接。",
    },
    # ---------------- 登录型（不进 Key 引擎） ----------------
    "csdn": {"name": "CSDN", "category": "publishing", "status": "login_only",
             "auth": "cookie", "base_url": "https://blog.csdn.net",
             "key": {"env": (), "files": ()},
             "notes": "登录/Cookie 型；发布走浏览器或 Cookie 注入，不纳入 Key 引擎（密码/凭证不加载）。"},
    "sciencenet": {"name": "科学网", "category": "publishing", "status": "login_only",
                   "auth": "cookie", "base_url": "http://blog.sciencenet.cn",
                   "key": {"env": (), "files": ()},
                   "notes": "账号密码型；登录/发布走浏览器，不纳入 Key 引擎。"},
    "pkulaw": {"name": "北大法宝", "category": "legal-data", "status": "login_only",
               "auth": "cookie", "base_url": "https://www.pkulaw.com",
               "key": {"env": (), "files": ()},
               "notes": "账号密码型；检索走浏览器/机构登录，不纳入 Key 引擎。"},
    "orcid": {"name": "ORCID", "category": "publishing", "status": "login_only",
              "auth": "oauth", "base_url": "https://pub.orcid.org",
              "key": {"env": ("ORCID_TOKEN",), "files": ()},
              "notes": "公共 API 无需 Key；写入需 OAuth（账号密码不是 API Key，不加载）。"},
    "email163": {"name": "网易 163 邮箱（SMTP）", "category": "email", "status": "planned",
                 "auth": "smtp", "base_url": "smtp.163.com",
                 "key": {"env": ("SMTP_PASSWORD",), "files": ()},
                 "notes": "授权码 SMTP 发送；适配器待做（v0.3）。"},
}


def list_providers() -> list[dict]:
    """人读清单（不含 Key；只给 key 来源路径与状态）。"""
    rows = []
    for pid, spec in PROVIDERS.items():
        key = spec.get("key") or {}
        rows.append({
            "provider": pid,
            "name": spec.get("name"),
            "category": spec.get("category"),
            "status": spec.get("status"),
            "auth": spec.get("auth"),
            "base_url": spec.get("base_url"),
            "env": list(key.get("env") or ()),
            "files": list(key.get("files") or ()),
            "notes": spec.get("notes", ""),
        })
    return rows
