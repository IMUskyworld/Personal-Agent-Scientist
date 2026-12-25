# labloop (Personal Agent Scientist)

**Turn “I want to know how X affects Y” into an automated research loop.**

[![CI](https://github.com/IMUskyworld/Personal-Agent-Scientist/actions/workflows/ci.yml/badge.svg)](https://github.com/IMUskyworld/Personal-Agent-Scientist/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![English](https://img.shields.io/badge/README-English-blue.svg)](README.md)
[![中文](https://img.shields.io/badge/README-中文-red.svg)](README.zh-CN.md)

[English](README.md) | [简体中文](README.zh-CN.md)

labloop turns a research question into a structured hypothesis, an experiment matrix, executable commands, parsed metrics, round-by-round analysis, next-round suggestions, and a self-contained HTML report. It works with existing training commands instead of locking you into a particular training framework. LLM-assisted design and analysis are optional; the workflow remains usable with deterministic offline rules and no API key.

```text
question → hypothesis + matrix → rendered commands → [approval] → serial execution
         → metric parsing → round analysis → next round → report
```

## What it solves

Researchers often run the same loop by hand: change a config, launch a handful of training jobs, copy metrics into a spreadsheet, and decide what to try next. labloop automates the mechanical part while keeping the judgment explicit and auditable.

| | |
| --- | --- |
| Actually runs the experiment | Matrix → command → serial execution → timeout/budget guardrails → local artifacts |
| Kills cleanly | A timeout or Ctrl+C terminates the entire process tree; streaming logs keep long runs off memory |
| Optional LLM judgment | OpenAI-compatible endpoints such as DeepSeek and Qwen can help with hypotheses and interpretation |
| Does not pretend to know | Best points and boundaries come from measured data; mismatched LLM claims are corrected |
| Honest fallback | Explicit `--backend llm` never silently falls back to offline; only `auto` mode may degrade, with a recorded reason |
| Generic recipes | Paste a command template and metric rule; any training script can be used; YOLO is a built-in example |
| Resumable | Completed runs are skipped on restart; interrupted work is preserved; changed results invalidate old conclusions |
| Self-contained report | `report.html` includes hand-built SVG charts and no external assets |

## Quick start

### Option A: run from source (recommended)

```powershell
git clone https://github.com/IMUskyworld/Personal-Agent-Scientist.git
cd Personal-Agent-Scientist
uv venv --python 3.11
uv pip install typer pydantic rich jinja2 httpx packaging
.venv\Scripts\activate
```

On Windows, source execution via `scripts/labloop_dev.py` also works when the checkout path contains non-ASCII characters or spaces.

### Option B: install the CLI

```powershell
pipx install git+https://github.com/IMUskyworld/Personal-Agent-Scientist.git
labloop version
```

Use an ASCII-only installation path when using an editable install on Windows; source execution is the safer option for paths containing Chinese characters or spaces.

### Try it offline

```powershell
# Offline mode: no LLM key required
python scripts/labloop_dev.py design "How does batch size affect training speed and accuracy?" `
    --recipe generic --command "python train.py --batch {batch} --seed 42" `
    --metric "accuracy=acc:\s*([0-9.]+)" --var batch=8,16,32,64

python scripts/labloop_dev.py plan demo       # dry-run: render commands, do not execute
python scripts/labloop_dev.py auto demo --yes --max-rounds 3
python scripts/labloop_dev.py report demo     # console + report.json + report.html
```

### DeepSeek mode

DeepSeek is available as a provider preset. It defaults to `https://api.deepseek.com`, model `deepseek-flash`, and JSON Output mode.

```powershell
$env:LABLOOP_LLM_PROVIDER = "deepseek"
$env:LABLOOP_LLM_API_KEY = "sk-..."   # DEEPSEEK_API_KEY is also accepted
python scripts/labloop_dev.py design "How does batch size affect YOLO speed and mAP50?" `
    --recipe yolo --var batch=8,16,32,64 --backend llm
```

### Qwen or any OpenAI-compatible endpoint

```powershell
$env:LABLOOP_LLM_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
$env:LABLOOP_LLM_MODEL = "qwen3.8-flash"
$env:LABLOOP_LLM_API_KEY = "sk-..."
python scripts/labloop_dev.py design "How does batch size affect YOLO speed and accuracy?" `
    --recipe yolo --var batch=8,16,32,64
```

Explicit `base_url`, `model`, and `json_mode` settings always override provider presets. API keys are read from the environment at call time and are never written to study artifacts, logs, reports, or experiment subprocesses.

### YOLO on a GPU machine

The training machine needs `ultralytics`; labloop itself does not install or depend on it.

```powershell
python scripts/labloop_dev.py design "How does batch size affect YOLO training speed and mAP50?" `
    --recipe yolo --var batch=8,16,32,64 --backend llm
python scripts/labloop_dev.py plan demo
python scripts/labloop_dev.py auto demo --yes --max-rounds 3 --timeout 3600
python scripts/labloop_dev.py report demo
```

## Commands

```text
labloop design "<question>"   generate a hypothesis and first-round matrix, create a study
labloop plan   <study>        dry-run: render this round's commands without executing
labloop run    <study>        execute this round (confirmation required; --yes skips it)
labloop analyze <study>       round analysis and next-round suggestions
labloop next   <study>        adopt a suggestion and create the next plan (--force overwrites)
labloop auto   <study>        execute → analyze → next round → ... → report
labloop report <study>        console report + report.json + report.html
labloop status <study>        study status
```

Exit codes: `0` completed · `1` one or more runs failed · `2` not performed (confirmation declined or non-interactive without `--yes`) · `3` internal error · `130` interrupted.

## Interface language

The CLI, prompts, error messages, console reports, and generated HTML reports are bilingual (Chinese default). Switch to English with:

- `--lang en` on the root command or any subcommand (including `--help`), e.g. `labloop --lang en --help` or `labloop report <study> --lang en`;
- environment variable `LABLOOP_LANG=en`;
- `language = "en"` in `labloop.toml` (top level).

Precedence is CLI > environment > config > built-in `zh`. HTML reports set `<html lang>` and translate all UI labels accordingly; newly generated offline heuristic summaries, findings, and LLM prompts also follow the selected language. JSON field names are unchanged, and previously saved analysis text is not rewritten retroactively.

## Study layout

```text
.labloop/studies/<slug>/
├── study.json              question, hypothesis, recipe, variable, fixed context
├── recipe.json             recipe snapshot for reproducibility
├── rounds/round-001/
│   ├── plan.json           commands for this round
│   ├── runs/<run-id>/      spec.json / command.txt / stdout.log / result.json
│   └── analysis.json       best point, findings, next suggestion, comparability check
├── report.json
└── report.html             self-contained report with hand-built SVG charts
```

## Safety boundaries

- Executing an experiment means **running your command with your permissions**. labloop requires interactive confirmation by default; `--yes` is an explicit informed choice, and non-interactive terminals refuse to execute without it.
- Budget guardrails: `--max-runs`, `--timeout` (per run), `--max-rounds`, and `--budget-min` (total wall-clock budget for `auto`). If `--max-runs` truncates a round, automatic looping stops rather than drawing conclusions from half a round.
- labloop does not install dependencies or change your environment. The LLM receives the question, hypothesis, result table, and environment summary with home paths redacted; keys never enter logs or reports, and are removed from experiment subprocess environments.
- Study names must be a single directory name (path traversal such as `..` and path separators are rejected). Artifacts stay inside the work directory.
- No telemetry.

## Comparison

| | labloop | wandb sweep | Optuna |
| --- | --- | --- | --- |
| What runs | arbitrary commands + metric parsing rules | fixed-framework training function | fixed-framework objective |
| Next round | LLM hypothesis + deterministic rules, reconciled with measurements | predefined search space | numerical optimization |
| Environment drift | per-run environment fingerprint and explicit comparability warnings | sweep metadata | mostly absent |
| Output | self-contained HTML + JSON, ready for an issue or meeting | cloud dashboard | platform records |

labloop is not a replacement for hyperparameter search libraries. Its goal is to turn “change one parameter, run it four times, and copy the numbers into a sheet” into a resumable, auditable loop.

## Development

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

Design notes, ADRs, the pre-implementation related-work survey, and the DeepSeek verification checklist:

- [`DEVELOPMENT.md`](DEVELOPMENT.md)
- [`docs/RELATED-WORK.md`](docs/RELATED-WORK.md)
- [`docs/DEEPSEEK-VERIFICATION.md`](docs/DEEPSEEK-VERIFICATION.md)
- [`docs/adr/`](docs/adr/)

Machine acceptance boundary: local verification focuses on design, configuration generation, reports, and analysis. Real YOLO training and real DeepSeek/Qwen endpoint verification are handoff items for a GPU machine.

## Agensi Skill package

An Agensi-ready wrapper lives in [`agensi-skill/labloop-research-loop`](agensi-skill/labloop-research-loop). It contains a deterministic, standard-library `SKILL.md` wrapper and a `plan → run → analyze` helper. The upload bundle is generated locally at `agensi-skill/dist/labloop-research-loop.zip` and is intentionally not committed to Git.

## License

MIT