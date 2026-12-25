# labloop（Personal Agent Scientist）

**把「我想研究 X 对 Y 的影响」变成自动执行的研究循环。**

[![CI](https://github.com/IMUskyworld/Personal-Agent-Scientist/actions/workflows/ci.yml/badge.svg)](https://github.com/IMUskyworld/Personal-Agent-Scientist/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![English](https://img.shields.io/badge/README-English-blue.svg)](README.md)
[![中文](https://img.shields.io/badge/README-中文-red.svg)](README.zh-CN.md)

[English](README.md) | [简体中文](README.zh-CN.md)

labloop 把一个研究问题变成结构化假设、实验矩阵、可执行命令、指标解析、逐轮分析、下一轮建议和自包含 HTML 报告。它面向已有训练命令，不绑定某个训练框架。LLM 设计与分析是可选项；没有 API key 时，确定性离线规则仍能保证完整流程可用。

```text
问题 → 假设 + 矩阵 → 渲染命令 → [确认] → 逐个执行
     → 指标解析 → 轮次分析 → 下一轮 → 报告
```

## 它解决什么问题

研究者经常重复同一套手工循环：改一个配置、跑几组训练、把指标复制到表格、再凭感觉决定下一组参数。labloop 自动化机械部分，同时把判断过程保持为显式、可审计的步骤。

| | |
| --- | --- |
| 真的替你跑实验 | 矩阵 → 命令 → 串行执行 → 超时/预算护栏 → 结果落盘 |
| 杀干净 | 超时或 Ctrl+C 会结束整个进程树；输出流式落盘，长日志不撑内存 |
| 判断交给 LLM（可选） | DeepSeek、Qwen 等 OpenAI 兼容端点可辅助假设与解读 |
| 不装懂 | 最佳点与边界永远由实测数据推导；LLM 结论与数据不符会被修正 |
| 不偷换后端 | 显式 `--backend llm` 失败会报错；只有 `auto` 模式允许降级并记录原因 |
| 通用配方 | 任意训练脚本可接入：`--command "python train.py --batch {batch}"` + 指标规则；内置 YOLO 示例 |
| 可恢复 | 重入自动跳过已完成 run；中断结果保留；结果变化后旧结论自动作废 |
| 自包含报告 | `report.html` 含手写 SVG 折线图，无外部资源 |

## 快速开始

### 方式一：直接跑源码（推荐）

```powershell
git clone https://github.com/IMUskyworld/Personal-Agent-Scientist.git
cd Personal-Agent-Scientist
uv venv --python 3.11
uv pip install typer pydantic rich jinja2 httpx packaging
.venv\Scripts\activate
```

Windows 中文路径或带空格路径下，可通过 `scripts/labloop_dev.py` 直接运行源码。

### 方式二：安装 CLI

```powershell
pipx install git+https://github.com/IMUskyworld/Personal-Agent-Scientist.git
labloop version
```

Windows 上如使用 editable install，请尽量使用纯 ASCII 安装路径；路径含中文或空格时优先使用源码运行方式。

### 试一下（离线模式）

```powershell
# 不需要 LLM key
python scripts/labloop_dev.py design "batch size 对训练速度和精度的影响" `
    --recipe generic --command "python train.py --batch {batch} --seed 42" `
    --metric "accuracy=acc:\s*([0-9.]+)" --var batch=8,16,32,64

python scripts/labloop_dev.py plan demo       # dry-run：只渲染，不执行
python scripts/labloop_dev.py auto demo --yes --max-rounds 3
python scripts/labloop_dev.py report demo     # console + report.json + report.html
```

### DeepSeek 模式

DeepSeek 是内置 provider 预设，默认端点为 `https://api.deepseek.com`、模型为 `deepseek-flash`，并启用 JSON Output。

```powershell
$env:LABLOOP_LLM_PROVIDER = "deepseek"
$env:LABLOOP_LLM_API_KEY = "sk-..."   # 也支持 DEEPSEEK_API_KEY
python scripts/labloop_dev.py design "我要研究 batch size 对 YOLO 训练速度和 mAP50 的影响" `
    --recipe yolo --var batch=8,16,32,64 --backend llm
```

### Qwen 或任意 OpenAI 兼容端点

```powershell
$env:LABLOOP_LLM_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
$env:LABLOOP_LLM_MODEL = "qwen3.8-flash"
$env:LABLOOP_LLM_API_KEY = "sk-..."
python scripts/labloop_dev.py design "我要研究 batch size 对 YOLO 训练速度和准确率的影响" `
    --recipe yolo --var batch=8,16,32,64
```

显式配置的 `base_url`、`model` 与 `json_mode` 始终覆盖 provider 预设。API key 只在调用时从环境变量读取，不写入 study 产物、日志、报告，也不会传入实验子进程。

### 在 GPU 机器上跑 YOLO

训练机器需要安装 `ultralytics`；labloop 自身不安装也不依赖它。

```powershell
python scripts/labloop_dev.py design "batch size 对 YOLO 训练速度和 mAP50 的影响" `
    --recipe yolo --var batch=8,16,32,64 --backend llm
python scripts/labloop_dev.py plan demo
python scripts/labloop_dev.py auto demo --yes --max-rounds 3 --timeout 3600
python scripts/labloop_dev.py report demo
```

## 命令

```text
labloop design "<问题>"   生成假设 + 第一轮矩阵，创建 study
labloop plan   <study>    dry-run：渲染本轮命令（不执行）
labloop run    <study>    执行本轮（需确认；--yes 跳过）
labloop analyze <study>   轮次分析 + 下一轮建议
labloop next   <study>    采纳建议 → 生成下一轮计划（--force 可覆盖已有计划）
labloop auto   <study>    全自动循环：执行→分析→下一轮→…→报告
labloop report <study>    报告（console + report.json + report.html）
labloop status <study>    状态一览
```

退出码：`0` 完成 · `1` 存在失败的 run · `2` 未执行（确认被拒/非交互无 `--yes`）· `3` 内部错误 · `130` 中断。

## 界面语言

CLI 帮助、交互确认、报错、console 报告与 HTML 报告均支持中英双语（默认中文）。切换方式：

- 命令行：根命令或任意子命令加 `--lang en`（含 `--help` 帮助页），例如 `labloop report <study> --lang en`；
- 环境变量：`LABLOOP_LANG=en`；
- 配置文件：`labloop.toml` 顶层写 `language = "en"`。

优先级：命令行 > 环境变量 > 配置文件 > 默认中文。英文模式下 HTML 报告会写出 `<html lang="en">` 并把全部界面标签译为英文；离线规则生成的分析摘要/依据与 LLM 提示词也随语言切换。JSON 字段名不变，已落盘的旧分析文本不会追溯改写。

## 工作目录

```text
.labloop/studies/<slug>/
├── study.json              研究问题、假设、配方、变量、固定上下文
├── recipe.json             配方快照（保证可复现）
├── rounds/round-001/
│   ├── plan.json           本轮要跑的命令
│   ├── runs/<run-id>/      spec.json / command.txt / stdout.log / result.json
│   └── analysis.json       最佳点、发现、下一轮建议、可比性检查
├── report.json
└── report.html             自包含报告（手写 SVG 折线图）
```

## 安全边界

- 执行实验等于**以你的权限运行你的命令**。labloop 默认要求交互确认；`--yes` 是显式知情选择，非交互终端没有 `--yes` 一律不执行。
- 预算护栏：`--max-runs` / `--timeout`（单 run）/ `--max-rounds` / `--budget-min`（auto 总时长）。`--max-runs` 截断时自动循环停止，不拿半轮数据下结论。
- labloop 不安装依赖、不改环境。LLM 只收到问题、假设、结果表格与环境摘要，家目录路径脱敏；密钥不入日志与报告，也不会传给实验子进程。
- study 名称只能是单一目录名（拒绝 `..`、路径分隔符等），产物不会写到运行目录之外。
- 无遥测。

## 与其它工具的区别

| | labloop | wandb sweep | Optuna |
| --- | --- | --- | --- |
| 跑的是 | 任意命令 + 指标解析规则 | 固定框架的 train function | 固定框架的 objective |
| 下一轮怎么定 | LLM 假设 + 确定性规则，必须与实测数据对账 | 预定义的搜索空间 | 纯数值优化 |
| 环境漂移 | 每 run 记录环境指纹，不一致时显式标记并降置信度 | 有 sweep 元数据 | 基本没有 |
| 产物 | 自包含 HTML + JSON，可直接贴 issue/组会 | 云端看板 | 平台内记录 |

labloop 不替代超参搜索库，它的目标是**把「改一个参数手跑四遍再抄数」变成一个可恢复、可审计的循环**。

## 开发

```powershell
uv venv --python 3.11
uv pip install typer pydantic rich jinja2 httpx packaging pytest pytest-cov ruff pyright
.venv\Scripts\activate
python -m pytest -q
powershell -NoProfile -File scripts/check.ps1
python scripts/verify_mvp.py
python scripts/export_schemas.py
python scripts/bench_overhead.py
```

设计文档、ADR、立项前同类项目调研和 DeepSeek 验收清单：

- [`DEVELOPMENT.md`](DEVELOPMENT.md)
- [`docs/RELATED-WORK.md`](docs/RELATED-WORK.md)
- [`docs/DEEPSEEK-VERIFICATION.md`](docs/DEEPSEEK-VERIFICATION.md)
- [`docs/adr/`](docs/adr/)

本机验收边界：本地验证聚焦设计、配置生成、报告与分析；真实 YOLO 训练和真实 DeepSeek/Qwen 端点验证属于 GPU 机器交接项。

## Agensi Skill 包

Agensi 包装位于 [`agensi-skill/labloop-research-loop`](agensi-skill/labloop-research-loop)，包含确定性的标准库 `SKILL.md` 包装和 `plan → run → analyze` 辅助脚本。上传 ZIP 在本地生成为 `agensi-skill/dist/labloop-research-loop.zip`，有意不提交到 Git。

## License

MIT