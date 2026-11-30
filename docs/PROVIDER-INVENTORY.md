# 支持的 Provider（示例清单）

> 公开版仅列出类型与接入方式，不含任何真实 Key/账号/内部路径。

| Provider | 认证方式 | 用途 |
|---|---|---|
| DeepSeek | Bearer | LLM 调用 |
| DashScope（百炼）| Bearer | Qwen 系列 LLM |
| 智谱 GLM | Bearer | LLM |
| GitHub | Token | 仓库/API |
| Gitee | access_token | 仓库/API |
| Zenodo | Bearer | DOI/预印本 |
| 通用 HTTP API | 由调用方配置 | 通过 `generic` 适配器接入 |

## 凭据管理

- 所有凭据仅从环境变量或本机 `KEY_DIR`（默认 `keys/`，不入库）读取；
- 严禁把 Key 写入仓库、日志或示例；
- 建议按用途分目录存放，并设置文件权限。
