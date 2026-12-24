# Workflow examples and report fields

## Example request

```text
Use $labloop-research-loop to study how batch size affects validation accuracy for my command:
python train.py --batch {batch} --seed 42
Try batch sizes 8, 16, 32, and 64. Parse `accuracy=acc:\s*([0-9.]+)`.
Do not execute yet; show me the plan first.
```

Expected plan-only behavior:

1. Ask only for missing command, metric, values, or direction.
2. Render four commands with a unique `{run_id}` per run.
3. Write `plan.json` under `.labloop-skill/`.
4. Show commands, fixed context, timeout, and run limit.
5. Stop and wait for explicit approval before `run --yes`.

## Script examples

Plan only:

```text
python research_loop.py plan \
  --question "How does batch size affect accuracy?" \
  --param batch \
  --values 8,16,32,64 \
  --metric accuracy \
  --regex "acc:\s*([0-9.]+)" \
  --command "python train.py --batch {batch} --seed 42" \
  --out .labloop-skill
```

Execute only after the user approves the rendered commands:

```text
python research_loop.py run --plan .labloop-skill/plan.json --cwd . --timeout 1800 --yes
python research_loop.py analyze --plan .labloop-skill/plan.json --results .labloop-skill/results.json
```

## Execution checklist

Before running:

- exact command text is shown;
- working directory exists;
- fixed context is explicit;
- metric regex has one capture group;
- `--max-runs` covers the full matrix;
- timeout is set;
- user approves the exact run.

After running:

- failed/timeout runs remain visible;
- missing metrics are reported as missing;
- best observed value is based only on measured data;
- a trend claim needs at least three usable points;
- comparability caveats mention changed context.

## Report fields

```text
question
hypothesis
param
metric
goal
fixed
runs[].params
runs[].status
runs[].metric
runs[].duration_s
analysis.best
analysis.boundary
analysis.next
analysis.note
trend
```

## Metric examples

```text
accuracy=acc:\s*([0-9.]+)
map50=mAP50:\s*([0-9.]+)
loss=val_loss:\s*([0-9.]+)
```

If the training script writes CSV/JSON instead of stdout, inspect a sample file and define an explicit parser outside this skill before claiming results.