# DeepSeek provider 验收（待 3090 / 有 key 环境执行）

本机无真实 DeepSeek API key，因此本次验收范围是：

- provider 预设解析（endpoint/model/json_mode）；
- `DEEPSEEK_API_KEY` 回退与 `LABLOOP_LLM_API_KEY` 优先级；
- MockTransport 断言请求 URL、Authorization、`response_format`；
- JSON 模式关闭与空白响应错误；
- 子进程密钥隔离。

真实端点验收前，请在能访问外网且具有有效 DeepSeek API key 的机器上执行：

```powershell
$env:LABLOOP_LLM_PROVIDER = "deepseek"
$env:DEEPSEEK_API_KEY = "sk-..."   # 或 LABLOOP_LLM_API_KEY
python scripts/labloop_dev.py design "batch size 对训练速度和精度的影响" `
    --recipe generic `
    --command "echo acc: 0.9 batch={batch}" `
    --metric "accuracy=acc:\s*([0-9.]+)" `
    --var batch=8,16,32,64 `
    --backend llm `
    --workdir .labloop-deepseek-smoke
```

验收标准：

1. exit code 0；
2. `study.json` 的 `hypothesis.source == "llm"`；
3. `study.json` 的 `backend == "llm"`；
4. 输出中无 API key；
5. 失败时显式 `--backend llm` 报错、不降级；`--backend auto` 按既有规则降级并记录原因。

若真实 API 返回不支持 `response_format`，可设置 `LABLOOP_LLM_JSON_MODE=false`（或 TOML `json_mode = false`）关闭该字段后重试；这不会影响 JSON 解析与严格校验。