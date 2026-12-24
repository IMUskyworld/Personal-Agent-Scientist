---
name: labloop-research-loop
description: Plan, run, analyze, and report parameter experiments on existing training commands. Use when the user asks how a parameter such as batch size, learning rate, seed, or image size affects a metric, or wants a repeatable research loop instead of one-off training runs.
metadata:
  short-description: Turn a parameter question into a repeatable experiment loop
  version: "0.2.0"
---

# labloop research loop

Use this skill when the user has an existing training command and wants to test how one numeric or categorical parameter affects a metric. It works in three modes: **plan only** (safe default), **local execute** (explicit user approval required), and **analyze existing results**.

The agent's own reasoning handles hypothesis framing and interpretation. The bundled script handles deterministic planning, command rendering, metric parsing, result analysis, and report fields. No additional LLM endpoint or API key is required.

## Safety boundaries

- Never execute a training command merely because the user asked for a plan. Start in plan-only mode.
- Before any local execution, show the exact command(s), working directory, timeouts, and `--max-runs` limit, then ask for explicit approval.
- Do not install dependencies, download datasets, change model weights, or modify the user's environment.
- Do not ask for or write API keys, tokens, or passwords into files, prompts, experiment commands, or reports.
- Keep fixed context identical across a comparison (dataset, model, epochs, seed, environment). Mention anything that differs.
- A single run is not enough to claim a reliable conclusion. Warn about noise when no repeats exist.
- The bundled script writes only inside its chosen output directory: `plan.json`, `results.json`, `analysis.json`, `report.md`, and per-run logs/result files.

## Default workflow (plan only)

1. Extract from the user request:
   - the research question;
   - the existing training command template with `{param}` placeholders;
   - the parameter name and candidate values;
   - the primary metric name and how to parse it;
   - fixed context already implied by the command;
   - optimization direction (`maximize` or `minimize`).
2. If a required item is missing, ask one concise clarifying question. Do not invent a command, metric, dataset, or metric formula.
3. Build a research plan with a hypothesis, first-round matrix, fixed context, and metric parser.
4. Prefer a command that writes each run to a unique output directory using `{run_id}`.
5. Show the rendered commands and ask for approval before execution. In plan-only mode, stop here.
6. If the user explicitly asks to execute locally and approves the exact commands, run them one at a time through `scripts/research_loop.py` with a timeout and a run-count limit.
7. Parse the metric from each run, compare values using the chosen goal, and identify the best observed value and whether it sits on a boundary.
8. Report findings with the measured values, fixed context, failures/timeouts, and any comparability caveat. Do not claim a trend from fewer than three usable points.
9. If at least two numeric points are valid and the user wants another round, suggest a narrow next round only when the data supports it: extrapolate at a boundary or shrink the interval around the best point. Ask again before executing a new round.

## Metric parsing rules

Use exactly one capture group in a regex. For example:

```text
accuracy=acc:\s*([0-9.]+)
loss=loss:\s*([0-9.]+)
```

The parser takes the last regex match in the log. If a metric is missing, report it as missing rather than inventing a value. For CSV or JSON metric sources, inspect the user's file and add a small, explicit parser instead of guessing a column.

## Choosing candidate values

- If the user gave values, use them exactly.
- If values are missing, propose a small first round and explain the range. Keep the first matrix within five runs unless the user explicitly asks for more.
- Respect `--max-runs`; never silently truncate a round.
- Use one variable in the first version. For two or more variables, explain that the current labloop core is single-variable and offer a one-variable-at-a-time plan.

## Scripts

- `scripts/research_loop.py`: deterministic planner, runner, metric parser, analyzer, and report writer. Run it with `--help` first. It is self-contained and uses only the Python standard library.
- `references/workflow.md`: examples, safety checklist, and report fields.
- `references/providers.md`: optional local labloop CLI notes and credential-handling rules.

## Deliverable

Return a concise report containing:

```text
Research question:
Hypothesis:
Parameter and values:
Fixed context:
Commands (plan or executed):
Measured table:
Best observed point:
Trend / boundary assessment:
Comparability caveats:
Files written:
Recommended next step:
```

If no command was executed, say so clearly. If a run failed or a metric was missing, keep it visible in the table.