from __future__ import annotations

from pathlib import Path

import pytest

from labloop.analyze.analyzer import analyze_round
from labloop.config import load_config
from labloop.design.heuristic import HeuristicBackend
from labloop.design.llm import LlmBackend
from labloop.domain.enums import Goal
from labloop.domain.models import ExperimentPlan, RunSpec
from labloop.errors import ConfigError
from labloop.i18n import L, get_language, normalize_language, resolve_language, set_language
from labloop.report.writer import build_report, write_html_report
from support import make_result, make_study


def test_normalize_and_resolve_precedence() -> None:
    assert normalize_language("zh-CN") == "zh"
    assert normalize_language("EN_us") == "en"
    assert normalize_language("bogus") is None
    env = {"LABLOOP_LANG": "en"}
    assert resolve_language(cli="zh", config="zh", env=env) == "zh"
    assert resolve_language(config="zh", env=env) == "en"
    assert resolve_language(config="en", env={}) == "en"
    assert resolve_language(env={}) == "zh"


def test_L_helper_and_set_language() -> None:
    assert L("中文", "English") == "中文"
    set_language("en")
    assert get_language() == "en"
    assert L("中文", "English") == "English"
    assert L("中文", "English", lang="zh") == "中文"
    set_language("zh")


def test_config_language_and_env_override(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert load_config(cwd=tmp_path).language == "zh"
    (tmp_path / "labloop.toml").write_text('language = "en"\n', encoding="utf-8")
    assert load_config(cwd=tmp_path).language == "en"
    monkeypatch.setenv("LABLOOP_LANG", "zh")
    assert load_config(cwd=tmp_path).language == "zh"
    monkeypatch.setenv("LABLOOP_LANG", "invalid")
    with pytest.raises(ConfigError):
        load_config(cwd=tmp_path)


def test_offline_analysis_and_report_english(tmp_path: Path) -> None:
    study = make_study()
    results = [make_result("8", 0.80), make_result("16", 0.85), make_result("32", 0.82)]
    plan = ExperimentPlan(
        round=1,
        created_at="2026-12-25T10:00:00+08:00",
        runs=[RunSpec(id=f"r-{r.params['batch']}", params=r.params, command="x") for r in results],
    )
    set_language("en")
    analysis = analyze_round(study=study, results=results, round_no=1, backend=HeuristicBackend())
    assert "gives the best" in analysis.summary
    assert "boundary" in analysis.summary or "interior" in analysis.summary

    report = build_report(study=study, rounds=[(1, plan, results, analysis)], stopped_reason="no_suggestion")
    en_html_path = tmp_path / "labloop-i18n-test-en.html"
    write_html_report(report, study, en_html_path, lang="en")
    html = en_html_path.read_text(encoding="utf-8")
    assert '<html lang="en">' in html
    assert "Experiment setup" in html
    assert "labloop Report" in html
    assert "实验设置" not in html

    set_language("zh")
    zh_html_path = en_html_path.with_name("labloop-i18n-test-zh.html")
    write_html_report(report, study, zh_html_path)
    zh_html = zh_html_path.read_text(encoding="utf-8")
    assert '<html lang="zh-CN">' in zh_html
    assert "实验设置" in zh_html


class _FakeLlmClient:
    def __init__(self) -> None:
        self.systems: list[str] = []

    def chat_json(self, *, system: str, user: str):
        self.systems.append(system)
        return {
            "hypothesis": {"statement": "s", "variable": "batch", "expected_effect": "e", "rationale": "r"},
            "parameter": {"name": "batch", "values": ["8", "16"]},
            "notes": [],
        }


def test_llm_system_prompt_follows_language() -> None:
    from labloop.design.backend import DesignHints
    from labloop.recipes.builtin import load_builtin

    recipe = load_builtin("yolo")
    hints = DesignHints(var_values={}, max_runs=4, goal=Goal.MAXIMIZE)
    client_zh, client_en = _FakeLlmClient(), _FakeLlmClient()
    set_language("zh")
    LlmBackend(client_zh).design(question="batch?", recipe=recipe, hints=hints)
    set_language("en")
    LlmBackend(client_en).design(question="batch?", recipe=recipe, hints=hints)
    assert "实验设计助手" in client_zh.systems[0]
    assert "experiment-design assistant" in client_en.systems[0]
