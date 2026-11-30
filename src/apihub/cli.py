# -*- coding: utf-8 -*-
"""api-hub 命令行（v0.2）：keys / providers / ffd / llm / tushare / http / audit。

用法：
    python -m apihub keys status
    python -m apihub providers list
    python -m apihub ffd entitlement [--full]
    python -m apihub ffd query --json '{"function":"history","codes":"600519.SH"}'
    python -m apihub llm chat --provider deepseek --message "你好" [--system ...]
    python -m apihub ds chat --message "你好"            # 兼容入口（= llm --provider deepseek）
    python -m apihub tushare query --api-name trade_cal --params '{"exchange":"SSE"}'
    python -m apihub http get gitee /api/v5/user         # 通用只读调用（按 provider 注入鉴权）
    python -m apihub audit tail [-n 20]

退出码：0 成功；1 调用/凭证失败（fail-closed）；2 参数错误。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .audit import AuditLog, default_audit_path
from .errors import ApiHubError
from . import deepseek, ffd, generic, llm, tushare
from .keys import key_status
from .providers import list_providers


def _print(data) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def _load_json_arg(raw: str) -> dict:
    if raw.startswith("@"):
        text = Path(raw[1:]).read_text(encoding="utf-8")
    else:
        text = raw
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ApiHubError(f"--json 不是合法 JSON：{exc}") from None
    if not isinstance(data, dict):
        raise ApiHubError("--json 必须是 JSON 对象")
    return data


def _parse_kv(pairs: list[str] | None) -> dict:
    out = {}
    for item in pairs or []:
        if "=" not in item:
            raise ApiHubError(f"--params 需要 k=v 形式：{item!r}")
        key, value = item.split("=", 1)
        out[key] = value
    return out


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="apihub",
        description="本地 API 调用引擎：统一 Key 加载 / 调用 / 审计（Key 只读不打印）",
    )
    parser.add_argument("--audit", default=None,
                        help=f"审计文件路径（默认 {default_audit_path()}；环境变量 API_HUB_AUDIT）")
    sub = parser.add_subparsers(dest="command", required=True)

    keys = sub.add_parser("keys", help="Key 自检（只显示掩码；登录型跳过）")
    keys.add_argument("action", choices=["status"])

    providers = sub.add_parser("providers", help="Provider 清单（不含 Key）")
    providers.add_argument("action", choices=["list"])

    ffd_p = sub.add_parser("ffd", help="FFD 金融数据")
    ffd_sub = ffd_p.add_subparsers(dest="ffd_action", required=True)
    ent = ffd_sub.add_parser("entitlement", help="权益/额度（零数据点）")
    ent.add_argument("--full", action="store_true", help="完整响应")
    q = ffd_sub.add_parser("query", help="统一查询（POST /api/query；按数据点计费）")
    q.add_argument("--json", required=True, help='JSON 对象或 @文件；必须含 "function"')

    llm_p = sub.add_parser("llm", help="OpenAI 兼容 LLM 调用（deepseek/dashscope/zhipu）")
    llm_sub = llm_p.add_subparsers(dest="llm_action", required=True)
    chat = llm_sub.add_parser("chat", help="chat/completions")
    chat.add_argument("--provider", default="deepseek",
                      help="deepseek / dashscope / zhipu（默认 deepseek）")
    group = chat.add_mutually_exclusive_group(required=True)
    group.add_argument("--json", help='{"messages":[...],"model":...}')
    group.add_argument("--message", help="用户消息（可选 --system）")
    chat.add_argument("--system", default=None, help="系统提示（与 --message 搭配）")
    chat.add_argument("--model", default=None, help="默认取 provider 配置")
    chat.add_argument("--max-tokens", type=int, default=2048)
    chat.add_argument("--temperature", type=float, default=0.2)
    chat.add_argument("--json-mode", action="store_true", help="response_format=json_object")

    ds_p = sub.add_parser("ds", help="兼容入口：DeepSeek chat")
    ds_sub = ds_p.add_subparsers(dest="ds_action", required=True)
    ds_chat = ds_sub.add_parser("chat", help="chat/completions")
    ds_group = ds_chat.add_mutually_exclusive_group(required=True)
    ds_group.add_argument("--json")
    ds_group.add_argument("--message")
    ds_chat.add_argument("--system", default=None)
    ds_chat.add_argument("--model", default="deepseek-chat")
    ds_chat.add_argument("--max-tokens", type=int, default=2048)
    ds_chat.add_argument("--temperature", type=float, default=0.2)
    ds_chat.add_argument("--json-mode", action="store_true")

    ts = sub.add_parser("tushare", help="Tushare Pro 调用（按积分/频次限制）")
    ts_sub = ts.add_subparsers(dest="ts_action", required=True)
    ts_q = ts_sub.add_parser("query", help="POST api.tushare.pro")
    ts_q.add_argument("--api-name", required=True)
    ts_q.add_argument("--params", default="{}", help="JSON 对象或 @文件")
    ts_q.add_argument("--fields", default="")

    http_p = sub.add_parser("http", help="通用只读/调用（按 provider 注入鉴权）")
    http_sub = http_p.add_subparsers(dest="http_action", required=True)
    h_get = http_sub.add_parser("get", help="GET（只读）")
    h_get.add_argument("provider")
    h_get.add_argument("path")
    h_get.add_argument("--params", action="append", help="k=v，可重复；或 --json 对象")
    h_get.add_argument("--json", default=None, help="查询参数 JSON 对象")

    audit = sub.add_parser("audit", help="审计查看")
    audit.add_argument("action", choices=["tail"])
    audit.add_argument("-n", type=int, default=20)
    return parser


def _run_llm_chat(args) -> dict:
    if args.json:
        payload = _load_json_arg(args.json)
        return llm.chat(
            args.provider,
            payload.get("messages") or [],
            model=payload.get("model"),
            max_tokens=int(payload.get("max_tokens") or 2048),
            temperature=float(payload.get("temperature") or 0.2),
            json_mode=bool(payload.get("json_mode")),
        )
    messages = []
    if args.system:
        messages.append({"role": "system", "content": args.system})
    messages.append({"role": "user", "content": args.message})
    return llm.chat(args.provider, messages, model=args.model,
                    max_tokens=args.max_tokens, temperature=args.temperature,
                    json_mode=args.json_mode)


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.audit:
        import os
        os.environ["API_HUB_AUDIT"] = args.audit
    try:
        if args.command == "keys":
            _print(key_status())
        elif args.command == "providers":
            _print(list_providers())
        elif args.command == "ffd":
            if args.ffd_action == "entitlement":
                _print(ffd.entitlement(full=args.full))
            else:
                payload = _load_json_arg(args.json)
                function = str(payload.pop("function", "") or "")
                if not function:
                    raise ApiHubError('--json 必须包含 "function"', provider="ffd")
                _print(ffd.query(function, **payload))
        elif args.command == "llm":
            _print(_run_llm_chat(args))
        elif args.command == "ds":
            args.provider = "deepseek"
            _print(_run_llm_chat(args))
        elif args.command == "tushare":
            params = _load_json_arg(args.params) if args.params.strip().startswith("{") else _load_json_arg(args.params)
            _print(tushare.query(args.api_name, params=params, fields=args.fields))
        elif args.command == "http":
            query = _load_json_arg(args.json) if args.json else _parse_kv(args.params)
            _print(generic.get_json(args.provider, args.path, params=query))
        elif args.command == "audit":
            _print(AuditLog(args.audit).tail(args.n))
        return 0
    except ApiHubError as exc:
        print(f"[fail-closed] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
