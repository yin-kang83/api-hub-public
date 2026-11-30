# 新增一个 API 服务（Provider）的标准模式

> 约定：**以后每新增一个 Key/API 服务，都按本模式进 `api-hub`**，不再临时写脚本。
> 流程：登记 → 加密钥读取 → 调通 → 测试 → 审计 → 文档 → 提交（过 secret 扫描）。

## 0. 先判断类型

| 类型 | 例子 | 处理 |
|---|---|---|
| 静态 API Key（Bearer/Header/Query/Body） | FFD、Tushare、Gitee、GitHub、Zenodo、DeepSeek | ✅ 进 api-hub |
| OpenAI 兼容 LLM | DeepSeek、DashScope、智谱 | ✅ 进 api-hub（`llm` 模块） |
| 账号密码 / Cookie / OAuth 登录 | CSDN、科学网、北大法宝、ORCID | ❌ 不进 Key 引擎；只登记为 `login_only`（走浏览器/人工） |
| 服务地址/用途不明 | legacy-upstream（`ck_…`） | ⏸ 登记为 `unknown`，**不探测**，确认后再接 |

## 1. 放好 Key（不入库）

- 新 Key 放 `$KEY_DIR/<服务名>.txt`（或已有位置）；
- 优先支持环境变量：`<P>_API_KEY` / `<P>_TOKEN`，其次 `<P>_KEY_FILE` 指向文件；
- 文件里可能混有账号密码（如 Findesk.txt 第一行）——**只按正则提取 Key，不整读回显**。

## 2. 在 `src/apihub/providers.py` 登记

```python
"新服务": {
    "name": "服务显示名",
    "category": "llm|data|code|doi|publishing|email|unknown",
    "status": "ready|planned|login_only|unknown",
    "auth": "bearer|header|query|body|none|smtp|oauth",
    "base_url": "https://api.example.com",
    "test_path": "/api/v1/whoami",          # 可选：零成本只读端点
    "key": {
        "env": ("NEWSERVICE_API_KEY",),
        "file_env": "NEWSERVICE_KEY_FILE",
        "files": (),
        "file_regex": None,                  # 若文件是 `Key = "..."` 形态，给带捕获组的正则
        "token_regex": re.compile(r"..." ),  # 直接匹配 Key 形态
    },
    "notes": "用途/计费/限额/验证时间",
},
```

## 3. 调用

- 通用 HTTP（Bearer/Header/Query/Body/匿名）→ 直接用 `apihub.generic`，无需新代码：

  ```python
  from apihub import generic
  r = generic.get_json("新服务", "/api/v1/xx")
  ```

- OpenAI 兼容 LLM → `apihub.llm.chat("新服务", messages)`（只需 provider 字段 `chat_path`/`default_model`）；
- 特殊协议（如 Tushare 的 POST 统一入口）→ 加一个小适配器模块（参考 `tushare.py`）。

## 4. CLI 自检与调用

```powershell
$env:PYTHONPATH = "$REPO/src"
python -m apihub providers list          # 清单（不含 Key）
python -m apihub keys status             # Key 掩码自检（登录型显示 skipped）
python -m apihub http get 新服务 /api/v1/whoami
```

## 5. 测试（必须离线）

- 新增 `tests/test_<provider>.py`，用 monkeypatch 模拟 `urlopen`，**不得消耗真实额度/点数**；
- 至少覆盖：正常响应、鉴权注入位置、HTTP 错误码映射、网络错误；
- 跑全量：`python -m pytest -q`（当前 **26 passed**）。

## 6. 审计与计费

- 所有调用自动写 `var/audit.jsonl`（provider/action/HTTP 状态/points/tokens/error_code）；
- 有计费的服务（FFD/Tushare 等）在 `notes` 写清计费单位与策略，并在批量任务前后跑零成本端点核对；
- 审计不含 Key、不含 prompt/请求正文。

## 7. 提交前（必须）

1. 跑 `python tools/secret_scan.py --staged`（拦截真实 Key 入库；测试假 Key 已 allowlist）；
2. 确认 `var/` 与 `.pytest_cache/` 未入库（`.gitignore` 已含）；
3. 更新 `docs/PROVIDER-INVENTORY.md` 的清单表（新增行）；
4. 提交信息写明：`feat(provider): <服务名>（<鉴权方式>，<计费说明>）`。

## 8. 不要做的事

- ❌ 不要把 Key 贴进代码/测试/日志/派单/提示词/截图；
- ❌ 不要探测 `status=unknown` 的服务地址；
- ❌ 不要把登录型账号密码当 API Key 加载；
- ❌ 不要在测试里真实调用计费接口（用 mock）。
