# ai-chat

基于 FastAPI + SSE 的流式对话后端。LLM 走 OpenAI 兼容协议，DeepSeek、Ollama 等任意兼容平台都能接。

## 技术栈

- Python 3.14+，依赖用 [uv](https://docs.astral.sh/uv/) 管理
- FastAPI + Uvicorn：HTTP 接口与 SSE 流式响应
- OpenAI Python SDK：重试交给 SDK 的 `max_retries`
- Pydantic v2 + pydantic-settings：请求校验与配置加载
- SQLAlchemy + SQLite：已建连接与表结构，**当前未启用**（见「当前限制」）

## 快速开始

```bash
# 1. 安装依赖
uv sync

# 2. 准备配置（必填 API_KEY）
cp .env.example .env   # 然后按下方表格修改

# 3. 启动（--reload 只对 .py 生效，改 .env 需手动重启）
uv run uvicorn app.main:app --reload
```

服务默认监听 `http://127.0.0.1:8000`。存活检查：`GET /` 返回 `{"message": "AI chat API is running"}`。
（`/docs` 页面依赖国外 CDN，国内可能白屏——白屏不代表后端挂了，看终端日志或直接打接口。）

## 配置项（.env）

| 变量 | 必填 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `API_KEY` | ✅ | — | 大模型 API Key，缺失时启动直接抛 `ValidationError` |
| `BASE_URL` | | `https://api.deepseek.com/v1` | OpenAI 兼容接口地址；接本地 Ollama 用 `http://localhost:11434/v1` |
| `MODEL` | | `deepseek-flash` | 模型名称 |
| `TIMEOUT` | | `30` | 单次请求超时（秒） |
| `MAX_RETRIES` | | `2` | 交给 SDK 的重试次数，一次调用最坏发 `1 + MAX_RETRIES` 个请求 |
| `CORS_ORIGINS` | | `["http://localhost:5173"]` | JSON 数组格式的白名单 |

三个容易踩的点：

1. `CORS_ORIGINS` 必须是 JSON 数组，例如 `CORS_ORIGINS=["http://localhost:5173","http://127.0.0.1:5173"]`。
2. `localhost` 与 `127.0.0.1` 在浏览器里是**两个不同的源**，CORS 逐字匹配，用哪个访问就配哪个。
3. 改完 `.env` 必须**重启进程**：`uvicorn --reload` 只监听 `.py` 文件变更。

> 仓库里的 `.env.example` 是早期模板（含未使用的 `DEEPSEEK_API_KEY` 与"本地配置"块），字段以本表为准。

## 部署

完整十步重装流程（命令 / 判据 / 失败回滚）见 [`docs/deploy-runbook.md`](docs/deploy-runbook.md)。装完用这三条自证：

```bash
# 1. 后端存活（systemd 托管，应返回 JSON 而不是连接拒绝）
curl -s http://127.0.0.1:8000/
# 2. SSE 逐帧（应看到一串 data: 帧逐步输出，而非一次性大响应）
curl -sN -X POST http://127.0.0.1/api/chat/stream \
  -H "Content-Type: application/json" \
  -d '{"session_id":"s1","messages":[{"role":"user","content":"hi"}]}'
# 3. 公网首页（浏览器打开 http://<公网IP>/ 能对话；本机也可用）
curl -I http://127.0.0.1/
```

安全基线：SSH 只认 key（`PasswordAuthentication no`）、`ufw` 只放 22/80/443、`fail2ban` 保护 SSH。**443 归自建 xray，上 HTTPS 前先决定谁让位。**

## 接口

### POST /chat —— 非流式

请求：

```json
{
  "session_id": "3f2a...-uuid",
  "messages": [{ "role": "user", "content": "你好" }]
}
```

响应：

```json
{
  "content": "你好，有什么可以帮你的？",
  "usage": { "prompt_tokens": 12, "completion_tokens": 30, "total_tokens": 42 }
}
```

`messages` 至少 1 条（Pydantic `min_length=1`），空数组在边界层直接返回 422。

### POST /chat/stream —— 流式（SSE）

请求体同上。响应为 `text/event-stream`，每帧以 `data: ` 前缀 + `\n\n` 结尾：

| 事件 | 载荷 | 含义 |
| :--- | :--- | :--- |
| `token` | `{"token": "你"}` | 增量文本 |
| `done` | `{"done": true, "usage": {...}}` | 协议终点，`usage` 可能缺省 |
| `error` | `{"error": "..."}` | 流内业务错误 |

命令行验证（Windows PowerShell，中文请求体写入文件避免编码问题）：

```bash
# body.json 内容为 {"session_id":"s1","messages":[{"role":"user","content":"你好"}]}
curl.exe -N -X POST http://127.0.0.1:8000/chat/stream -H "Content-Type: application/json" -d "@body.json"
```

响应头包含 `Cache-Control: no-cache`、`Connection: keep-alive`、`X-Accel-Buffering: no`（后者用于让 Nginx 关闭缓冲，保证逐字下发）。

## 错误处理

异常映射集中在 `app/llm_client.py`，`except` 顺序必须**子类在前**（`APITimeoutError` 是 `APIConnectionError` 的子类）：

| 上游情况 | 自定义异常 | 非流式 HTTP | 流式表现 |
| :--- | :--- | :--- | :--- |
| 请求超时 | `LLMTimeoutError` | 504 | `error` 帧 |
| 429 限流 | `LLMRateLimitError` | 429 | `error` 帧 |
| 其余 HTTP 状态（400/401/404） | `LLMUpstreamError`（带状态码） | 502 | `error` 帧 |
| DNS/TCP 连不上 | `LLMUpstreamError` | 502 | `error` 帧 |

流式接口的异常由 `event_generator` 捕获后以 `error` 帧发出，**HTTP 状态仍是 200**——握手早已完成，没法再改状态码，这也是前端必须解析 `error` 帧的原因。

## 目录结构

```
app/
├── main.py          路由、CORS 中间件、三个异常处理器
├── chat_service.py  会话历史（进程内 dict，超过 20 条裁掉最早的）
├── llm_client.py    调用上游 + 异常映射（重试归属 SDK）
├── models.py        Pydantic 请求/响应模型
├── config.py        Settings（从 .env 读取并校验）
├── exceptions.py    自定义业务异常
├── dps.py           依赖注入 get_chat_service（lru_cache → 单例）
└── database.py      SQLAlchemy 初始化（预留）
```

## 当前限制

- **会话历史存在进程内存**：重启即丢；`chat.db` 已建好但未启用，多进程部署时各自一份历史。
- **全链路同步**：客户端断开后，后端线程仍会把上游流拉完（`GeneratorExit` 递不进阻塞 I/O）。异步改造排在 W12。
- 历史超过 20 条会被裁剪（`chat_service.max_history`），长会话的早期上下文会丢失。
