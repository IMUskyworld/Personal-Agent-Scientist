# ADR 0004：LLM provider 预设，而不是按厂商复制后端

- 状态：已采纳（2026-12-24）
- 背景：DeepSeek、Qwen 等主流端点都提供 OpenAI 兼容的 `POST /chat/completions`。如果为每家厂商新增一个 `DesignBackend`/`LlmBackend`，会重复已有重试、JSON 校验、降级与密钥隔离逻辑，增加维护成本。
- 决策：
  1. 保留单个 `LlmClient` + `LlmBackend`，新增 `provider` 预设层（`custom` / `deepseek` / `qwen`）；
  2. 预设只提供默认 `base_url`、`model` 和 `json_mode`，显式配置与 `LABLOOP_LLM_*` 环境变量始终优先；
  3. DeepSeek 预设默认使用 `https://api.deepseek.com` / `deepseek-flash`，发送 `response_format={"type":"json_object"}`，并允许以 `DEEPSEEK_API_KEY` 作为 `LABLOOP_LLM_API_KEY` 的回退；
  4. `DEEPSEEK_API_KEY` 与 `LABLOOP_LLM_API_KEY` 一样从实验子进程环境中剔除；provider 无效时在配置层报结构化 `CONFIG_INVALID`，不让 JavaScript/Python 栈泄漏到 CLI。
- 理由：避免 SDK 依赖和厂商分叉；兼容端点统一走一条经过测试的 httpx 路径；DeepSeek 的特殊能力（JSON Output、标准 key 变量）作为显式能力封装在配置解析与请求构造中。
- 代价：不同厂商的非标准扩展（如 thinking、reasoning_effort）暂不暴露；需要时再以 provider 扩展字段逐个加入，而不是复制后端。