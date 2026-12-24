#!/usr/bin/env python3
"""Self-contained labloop research-loop helper for Agensi skills.

This file deliberately uses only the Python standard library: Agensi materializes
each bundled script into a temporary file before running it, so a script cannot
import sibling files from the ZIP. Commands are executed only with --yes.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import signal
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def values_from(raw: str) -> list[str]:
    values = [item.strip() for item in raw.split(",") if item.strip()]
    if not values:
        raise ValueError("--values must contain at least one value")
    return values


def render(template: str, params: dict[str, str], run_id: str, round_no: int) -> str:
    try:
        return template.format_map({**params, "run_id": run_id, "round": str(round_no)})
    except KeyError as exc:
        raise ValueError(f"command template is missing value {exc.args[0]!r}") from exc


def run_dir_for(out: Path, run_id: str) -> Path:
    path = out / "runs" / run_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_metric(log_path: Path, pattern: str) -> float | None:
    if not log_path.is_file():
        return None
    text = log_path.read_text(encoding="utf-8", errors="replace")
    try:
        matches = list(re.finditer(pattern, text))
    except re.error as exc:
        raise ValueError(f"invalid metric regex: {exc}") from exc
    for match in reversed(matches):
        raw = match.group(1) if match.groups() else match.group(0)
        try:
            value = float(raw)
        except (TypeError, ValueError):
            continue
        return value if math.isfinite(value) else None
    return None


def kill_tree(proc: subprocess.Popen[bytes]) -> None:
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False)
    else:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except (OSError, ProcessLookupError):
            proc.kill()


def execute(command: str, cwd: Path, log_path: Path, timeout_s: float) -> tuple[str, int | None, float, bool]:
    started = time.perf_counter()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("wb") as log:
        if os.name == "nt":
            argv: str | list[str] = f'cmd /c "{command}"'
            popen_kwargs: dict[str, object] = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        else:
            argv = ["sh", "-c", command]
            popen_kwargs = {"start_new_session": True}
        proc = subprocess.Popen(argv, cwd=str(cwd), stdout=log, stderr=subprocess.STDOUT, **popen_kwargs)
        timed_out = False
        try:
            code = proc.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            kill_tree(proc)
            code = proc.wait()
    duration = round(time.perf_counter() - started, 3)
    if timed_out:
        status = "timeout"
    elif code == 0:
        status = "ok"
    else:
        status = "failed"
    return status, code, duration, timed_out


def cmd_plan(args: argparse.Namespace) -> int:
    values = values_from(args.values)
    max_runs = max(1, args.max_runs)
    if len(values) > max_runs:
        raise ValueError(f"{len(values)} values exceed --max-runs={max_runs}")
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    fixed: dict[str, str] = {}
    for item in args.fixed:
        if "=" not in item:
            raise ValueError(f"--fixed expects name=value, got {item!r}")
        name, value = item.split("=", 1)
        fixed[name] = value
    runs = []
    for index, value in enumerate(values, 1):
        run_id = f"r001-{args.param}-{index:02d}"
        params = {args.param: value}
        runs.append(
            {
                "id": run_id,
                "params": params,
                "command": render(args.command, params, run_id, 1),
                "value": value,
            }
        )
    plan = {
        "schema": "labloop-agensi-plan/1",
        "created_at": now(),
        "question": args.question,
        "hypothesis": args.hypothesis or f"Explore how {args.param} affects {args.metric} within {', '.join(values)}.",
        "param": args.param,
        "metric": args.metric,
        "regex": args.regex,
        "goal": args.goal,
        "fixed": fixed,
        "runs": runs,
        "max_runs": max_runs,
    }
    write_json(out / "plan.json", plan)
    print(
        json.dumps(
            {"plan": str(out / "plan.json"), "runs": len(runs), "commands": [r["command"] for r in runs]},
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    if not args.yes:
        print(
            "Refusing to execute without --yes. Show the user the commands and get explicit approval first.",
            file=sys.stderr,
        )
        return 2
    plan_path = Path(args.plan).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    out = Path(args.out).resolve() if args.out else plan_path.parent
    cwd = Path(args.cwd).resolve()
    if not cwd.is_dir():
        raise ValueError(f"working directory does not exist: {cwd}")
    results = []
    for run in plan["runs"]:
        run_id = run["id"]
        run_out = run_dir_for(out, run_id)
        log_path = run_out / "stdout.log"
        write_json(run_out / "spec.json", run)
        status, code, duration, _timed_out = execute(run["command"], cwd, log_path, args.timeout)
        metric = parse_metric(log_path, plan["regex"]) if status == "ok" else None
        result = {
            "run_id": run_id,
            "params": run["params"],
            "status": status,
            "exit_code": code,
            "duration_s": duration,
            "metric": metric,
            "log": str(log_path),
            "finished_at": now(),
        }
        write_json(run_out / "result.json", result)
        results.append(result)
        print(f"{run_id}: {status}, metric={metric if metric is not None else 'missing'}, duration={duration}s")
    write_json(out / "results.json", {"plan": str(plan_path), "results": results})
    return 0


def usable_points(results: list[dict]) -> list[tuple[float | None, str, float]]:
    points = []
    for item in results:
        if item.get("status") != "ok" or item.get("metric") is None:
            continue
        metric = float(item["metric"])
        raw = next(iter((item.get("params") or {}).values()), "")
        try:
            numeric = float(raw)
        except (TypeError, ValueError):
            numeric = None
        points.append((numeric, str(raw), metric))
    return points


def suggest(points: list[tuple[float | None, str, float]], goal: str) -> dict:
    if len(points) < 2:
        return {"best": None, "boundary": False, "next": [], "note": "fewer than two usable points"}
    if any(item[0] is None for item in points):
        return {"best": None, "boundary": False, "next": [], "note": "non-numeric parameter values"}
    ordered = sorted(points, key=lambda item: item[0] or 0.0)
    best = max(ordered, key=lambda item: item[2]) if goal == "maximize" else min(ordered, key=lambda item: item[2])
    index = ordered.index(best)
    boundary = index in (0, len(ordered) - 1)
    numeric = [item[0] for item in ordered]
    assert all(value is not None for value in numeric)
    nums = [float(value) for value in numeric if value is not None]
    if boundary:
        step = min(nums[i + 1] - nums[i] for i in range(len(nums) - 1))
        candidate = nums[index] + step if index == len(nums) - 1 else nums[index] - step
        next_values = [candidate] if candidate > 0 else []
        note = (
            "best point is on a boundary; extrapolate one step"
            if next_values
            else "extrapolation would be non-positive"
        )
    else:
        candidates = [round((nums[index - 1] + nums[index]) / 2, 6), round((nums[index] + nums[index + 1]) / 2, 6)]
        next_values = [value for value in dict.fromkeys(candidates) if value not in nums]
        note = "best point is interior; shrink around it"
    return {"best": {"value": best[1], "metric": best[2]}, "boundary": boundary, "next": next_values, "note": note}


def cmd_analyze(args: argparse.Namespace) -> int:
    plan_path = Path(args.plan).resolve()
    results_path = Path(args.results).resolve()
    plan = json.loads(plan_path.read_text(encoding="utf-8"))
    payload = json.loads(results_path.read_text(encoding="utf-8"))
    results = payload.get("results", payload if isinstance(payload, list) else [])
    points = usable_points(results)
    analysis = suggest(points, plan.get("goal", "maximize"))
    trend = None
    if len(points) >= 3 and all(item[0] is not None for item in points):
        ordered = sorted(points, key=lambda item: item[0] or 0.0)
        deltas = [ordered[i + 1][2] - ordered[i][2] for i in range(len(ordered) - 1)]
        if all(delta > 0 for delta in deltas):
            trend = "monotonic increase"
        elif all(delta < 0 for delta in deltas):
            trend = "monotonic decrease"
        elif all(abs(delta) < 1e-12 for delta in deltas):
            trend = "flat"
        else:
            trend = "non-monotonic"
    report = {
        "question": plan.get("question"),
        "hypothesis": plan.get("hypothesis"),
        "param": plan.get("param"),
        "metric": plan.get("metric"),
        "goal": plan.get("goal"),
        "fixed": plan.get("fixed", {}),
        "results": results,
        "usable_points": len(points),
        "analysis": analysis,
        "trend": trend,
        "generated_at": now(),
    }
    out = Path(args.out).resolve() if args.out else plan_path.parent
    write_json(out / "analysis.json", report)
    lines = [
        "# labloop research report",
        "",
        f"Question: {plan.get('question')}",
        f"Hypothesis: {plan.get('hypothesis')}",
        f"Parameter: `{plan.get('param')}`; metric: `{plan.get('metric')}` ({plan.get('goal')})",
        f"Fixed context: `{json.dumps(plan.get('fixed', {}), ensure_ascii=False)}`",
        "",
        "| value | status | metric | duration_s |",
        "| --- | --- | --- | --- |",
    ]
    for item in results:
        value = next(iter((item.get("params") or {}).values()), "")
        metric = item.get("metric")
        lines.append(
            f"| {value} | {item.get('status')} | "
            f"{metric if metric is not None else 'missing'} | {item.get('duration_s')} |"
        )
    lines.extend(
        [
            "",
            f"Best observed: {analysis['best']}",
            f"Boundary: {analysis['boundary']}",
            f"Trend: {trend or 'insufficient data'}",
            f"Next suggested values: {analysis['next'] or 'none'} ({analysis['note']})",
            "",
        ]
    )
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Plan, run, analyze, and report parameter experiments.")
    sub = parser.add_subparsers(dest="command", required=True)
    plan = sub.add_parser("plan", help="render commands and write plan.json without executing")
    plan.add_argument("--question", required=True)
    plan.add_argument("--param", required=True)
    plan.add_argument("--values", required=True, help="comma-separated values")
    plan.add_argument("--metric", required=True)
    plan.add_argument("--regex", required=True, help="regex with exactly one capture group")
    plan.add_argument("--command", required=True, help="command template using {param} and optional {run_id}")
    plan.add_argument("--goal", choices=["maximize", "minimize"], default="maximize")
    plan.add_argument("--fixed", action="append", default=[], help="name=value (repeatable)")
    plan.add_argument("--hypothesis")
    plan.add_argument("--max-runs", type=int, default=8)
    plan.add_argument("--out", default=".labloop-skill")
    plan.set_defaults(func=cmd_plan)
    run = sub.add_parser("run", help="execute a plan after explicit approval")
    run.add_argument("--plan", required=True)
    run.add_argument("--cwd", default=".")
    run.add_argument("--timeout", type=float, default=1800.0)
    run.add_argument("--out")
    run.add_argument("--yes", action="store_true", help="confirm execution")
    run.set_defaults(func=cmd_run)
    analyze = sub.add_parser("analyze", help="analyze results and write report.md")
    analyze.add_argument("--plan", required=True)
    analyze.add_argument("--results", required=True)
    analyze.add_argument("--out")
    analyze.set_defaults(func=cmd_analyze)
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return args.func(args)
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
