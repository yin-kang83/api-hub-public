# api-hub · 本地 API 调用引擎（v0.2.0）

> 目的：**不要再为每次取数/调模型临时写脚本**。统一 Key 加载 + 调用 + 审计 + 错误口径。
> 私有本地工具；**不含任何 Key**；Key 只从环境变量 / `$KEY_DIR/` 读取，绝不打印、绝不入库。

## 为什么

- 项目里散落着 FFD / DeepSeek / Gitee 等调用，每次临时写：容易重复、容易把 Key 带进日志/仓库、计费不可追踪；
- 本仓把「Key 从哪来、调用怎么做、花了多少点/token、失败码是什么」收敛为一个包 + CLI。

## 内置 provider（v0.2：LLM/数据/代码托管/DOI）

| provider | 用途 | 凭据来源（按优先级） |
|---|---|---|
| LLM | DeepSeek / DashScope / 智谱 | `llm chat --provider ...` |
| 数据 | FFD / Tushare | `ffd ...` / `tushare query ...` |
| 代码托管 | Gitee / GitHub | `http get gitee /api/v5/user` 等 |
| DOI | Zenodo | 公开 records 免 Key；deposit 用 token |
| 登录型 | CSDN / 科学网 / 北大法宝 / ORCID | **不加载**（`login_only`，走浏览器） |

完整盘点与 Key 来源见 `docs/PROVIDER-INVENTORY.md`；**新增服务标准模式见 `docs/ADDING-PROVIDER.md`**。

> 与 `FFD接入说明-20261117.md`；本仓与其口径对齐（见 `docs/FFD-INTEGRATION.md`）。

## 安装/使用（无需 pip 安装，零第三方依赖）

```powershell
$env:PYTHONPATH = "$REPO/src"

& $PY -m apihub keys status                 # Key 自检：只显示掩码
& $PY -m apihub ffd entitlement             # FFD 权益/额度（零数据点）
& $PY -m apihub ffd query --json '{"function":"history","codes":"600519.SH","indicators":"close","start_date":"2026-06-02","end_date":"2026-06-02","options":"CPS:1"}'
& $PY -m apihub ds chat --message "用一句话解释增值税留抵" --max-tokens 200
& $PY -m apihub audit tail -n 10            # 审计（不含 Key / prompt 正文）
```

Python 代码内复用：

```python
import sys
sys.path.insert(0, r"$REPO/src")
from apihub import ffd, deepseek

ent = ffd.entitlement()                      # 0 点数
r = ffd.query("history", codes="600519.SH", indicators="close",
              start_date="2026-06-02", end_date="2026-06-02", options="CPS:1")
print(r["points"], r["body"])                # 单次实际扣点
ans = deepseek.chat([{"role": "user", "content": "你好"}])
```

## 红线（必须遵守）

1. **不打印 Key**：本工具只输出掩码；`$KEY_DIR/` 目录/`Findesk.txt` 全文禁止回显（首行是账号密码）；
2. **不把 Key 写进仓库/日志/派单/提示词/截图**；审计文件 `var/audit.jsonl` 已 gitignore；
3. **不猜接口**：FFD 错误按 `error_code` 原样上报（`API_KEY_INVALID` / `API_KEY_DISABLED` / `PREFLIGHT_QUOTA_NOT_ENOUGH` / `FUNCTION_NOT_PUBLIC` / `UNSUPPORTED_FUNCTION` / HTTP 429）；
4. **计费纪律**：FFD 批量任务前后各跑一次 `entitlement`；先单股/短日期/少字段验证，再扩范围；各额度池独立不可互换；
5. **数据口径**：结论须标注「来源：FFD API + 数据时点 + 查询时间」，不构成投资建议，不生成买卖/价位建议。

## 提交前密钥扫描\n\n```powershell\n& $PY tools/secret_scan.py --staged   # 真实 Key 精确比对 + 形态扫描；命中 exit 1\n```\n\n## 测试

```powershell
$env:PYTHONPATH = "$REPO/src;$PYLIBS"
& $PY -m pytest -q        # 全离线（mock urllib），不消耗任何点数/token（当前 26 passed）
```

## 何时不要用

- 需要组合语义（PIT、龙虎榜席位、ETF 组合能力）→ 走官方 MCP/专用端点，REST 单条 query 不等价；
- 需要离线复现历史调用 → 用审计记录 + 自行保存响应（本仓不落业务响应，避免数据外溢）；
- 高敏密钥（生产账号）→ 不要放进 `$KEY_DIR/` 明文目录。

## 目录

```
src/apihub/keys.py      Key 加载/掩码（不与审计混合）
src/apihub/ffd.py       FFD entitlement/query（audit 记录 points）
src/apihub/deepseek.py  DeepSeek chat（audit 记录 tokens）
src/apihub/audit.py     JSONL 审计（白名单 extra，不含 Key/正文）
src/apihub/cli.py       python -m apihub 命令
docs/FFD-INTEGRATION.md 与 legacy-upstream 脚本/说明的对齐与差异
tests/                  全离线测试
```

## 开源边界声明

本仓库为 **本地 API 调用引擎的公开参考实现**，仅包含统一 Key 加载、调用封装、审计与示例代码。

- **不含**：任何真实 API Key、账号密码、凭据目录内容、客户数据与内部部署配置；
- 凭据一律通过环境变量或本机密钥目录读取，不随仓库分发；示例中的 key/路径均为占位符；
- 上游第三方服务（DeepSeek、DashScope、GitHub、Zenodo 等）由其自身条款约束；
- 本仓库不构成任何专业意见；商业授权/合作请联系作者。
