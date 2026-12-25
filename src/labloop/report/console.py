"""Console rendering (DEVELOPMENT.md §13.1)."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table

from labloop.analyze.rules import to_float
from labloop.domain.enums import RunStatus
from labloop.domain.models import ExperimentPlan, Report, RoundAnalysis, RunResult, Study
from labloop.i18n import L

STATUS_DISPLAY: dict[RunStatus, tuple[str, str]] = {
    RunStatus.OK: ("✓", "green"),
    RunStatus.FAILED: ("✗", "red"),
    RunStatus.TIMEOUT: ("~", "yellow"),
    RunStatus.INTERRUPTED: ("!", "yellow"),
}

STATUS_ASCII: dict[RunStatus, str] = {
    RunStatus.OK: "OK",
    RunStatus.FAILED: "FAIL",
    RunStatus.TIMEOUT: "TIME",
    RunStatus.INTERRUPTED: "INTR",
}


def _unicode_ok(console: Console) -> bool:
    encoding = getattr(getattr(console, "file", None), "encoding", None) or "utf-8"
    try:
        "✓✗→∈".encode(encoding)
        return True
    except (LookupError, UnicodeEncodeError):
        return False


def render_study_brief(console: Console, study: Study) -> None:
    console.print(f"[bold]{L('研究问题', 'Research question')}[/] {study.question}")
    label_recipe = L("配方", "Recipe")
    label_backend = L("后端", "Backend")
    label_goal = L("目标", "Goal")
    console.print(
        f"[dim]study[/] {study.slug} · [dim]{label_recipe}[/] {study.recipe_id} · "
        f"[dim]{label_backend}[/] {study.backend.value} · "
        f"[dim]{label_goal}[/] {study.goal.value} {study.primary_metric}"
    )
    console.print(f"[dim]{L('变量', 'Variable')}[/] {study.parameter.name} ∈ {', '.join(study.parameter.values)}")
    console.print(f"[dim]{L('实验目录', 'Work directory')}[/] {study.cwd}")
    left, right = L("（", "("), L("）", ")")
    console.print(
        f"[dim]{L('假设', 'Hypothesis')}[/] {study.hypothesis.statement} "
        f"[dim]{left}{study.hypothesis.source.value}{right}[/]"
    )


def render_plan(console: Console, plan: ExperimentPlan) -> None:
    title = L(f"第 {plan.round} 轮计划（{len(plan.runs)} 个 run）", f"Round {plan.round} plan ({len(plan.runs)} runs)")
    table = Table(title=title, title_justify="left", show_edge=False)
    table.add_column("run", no_wrap=True)
    table.add_column(L("参数", "Parameter"), no_wrap=True)
    table.add_column(L("命令", "Command"))
    for spec in plan.runs:
        params = ", ".join(f"{key}={value}" for key, value in spec.params.items())
        table.add_row(spec.id, params, f"[dim]{spec.command}[/]")
    console.print(table)
    for note in plan.notes:
        console.print(f"[dim]· {note}[/]")


def _ordered_by_param(study: Study, results: list[RunResult]) -> list[RunResult]:
    """Sort runs by the parameter value (numeric when possible) for readable tables."""
    param = study.parameter.name
    values = [to_float(result.params.get(param, "")) for result in results]
    if results and all(value is not None for value in values):
        return [result for _value, result in sorted(zip(values, results, strict=True), key=lambda pair: pair[0] or 0.0)]
    return list(results)


def render_results(console: Console, study: Study, results: list[RunResult]) -> None:
    unicode_ok = _unicode_ok(console)
    table = Table(title=L("执行结果", "Run results"), title_justify="left", show_edge=False)
    table.add_column("run", no_wrap=True)
    table.add_column(study.parameter.name, no_wrap=True)
    table.add_column(study.primary_metric, justify="right", no_wrap=True)
    table.add_column(L("耗时", "Duration"), justify="right", no_wrap=True)
    table.add_column(L("状态", "Status"), no_wrap=True)
    table.add_column(L("指标", "Metrics"), overflow="fold")
    for result in _ordered_by_param(study, results):
        glyph, style = STATUS_DISPLAY[result.status]
        if not unicode_ok:
            glyph = STATUS_ASCII[result.status]
        metric = result.metrics.get(study.primary_metric)
        metric_text = f"{metric:.4g}" if metric is not None else "—"
        others = L("、", ", ").join(
            f"{name}={value:.4g}" for name, value in result.metrics.items() if name != study.primary_metric
        )
        table.add_row(
            result.run_id,
            result.params.get(study.parameter.name, "?"),
            metric_text,
            f"{result.duration_s:.1f}s",
            f"[{style}]{glyph}[/]",
            f"[dim]{others or '—'}[/]",
        )
    console.print(table)


def render_analysis(console: Console, analysis: RoundAnalysis) -> None:
    head = L(
        f"[bold]第 {analysis.round} 轮分析[/]（{analysis.generated_by.value}，置信度 {analysis.confidence.value}）",
        f"[bold]Round {analysis.round} analysis[/] ({analysis.generated_by.value}, {analysis.confidence.value})",
    )
    console.print(head)
    console.print(f"  {analysis.summary}")
    for finding in analysis.findings:
        console.print(f"  [dim]·[/] [dim][{finding.kind}][/] {finding.detail}")
    if analysis.next is not None:
        values_text = ", ".join(analysis.next.values)
        next_label = L("下一轮建议", "Next-round suggestion")
        console.print(
            f"  [green]{next_label}[/]{L('：', ': ')}{analysis.next.param} ∈ {values_text} —— {analysis.next.rationale}"
        )
    if not analysis.comparability.ok:
        issues = L("；", "; ").join(analysis.comparability.issues)
        console.print(f"  [yellow]{L('可比性警告：', 'Comparability warning: ')}{issues}[/]")
    if analysis.fallback_reason:
        console.print(f"  [yellow]{analysis.fallback_reason}[/]")


def render_report(console: Console, report: Report, *, artifacts: dict[str, str] | None = None) -> None:
    console.print()
    console.print(f"[bold]{L('labloop 报告', 'labloop Report')}[/] · {report.study_slug} · [dim]{report.question}[/]")
    if report.best_overall is not None:
        label_best = f"{L('最佳', 'Best')}{L('：', ': ')}"
        console.print(
            f"[bold green]{label_best}[/]{report.best_overall.param}={report.best_overall.value} → "
            f"{report.best_overall.metric_value:.4g}"
        )
    if report.stopped_reason:
        stopped = L(f"[dim]停止原因：{report.stopped_reason}[/]", f"[dim]Stopped reason: {report.stopped_reason}[/]")
        console.print(stopped)
    for round_data in report.rounds:
        ok_count = sum(1 for result in round_data.runs if result.status == RunStatus.OK)
        summary = round_data.analysis.summary if round_data.analysis else L("（未分析）", "(not analyzed)")
        label = L(f"[dim]第 {round_data.round} 轮[/]", f"[dim]Round {round_data.round}[/]")
        console.print(f"  {label} {ok_count}/{len(round_data.runs)} ok · {summary}")
    if artifacts:
        for name, value in artifacts.items():
            console.print(f"[dim]{name}[/] {value}")
