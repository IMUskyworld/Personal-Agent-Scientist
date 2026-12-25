from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEV = ROOT / "scripts" / "labloop_dev.py"


def run_cli(*args: str, cwd: Path, env_extra: dict[str, str] | None = None) -> tuple[int, str]:
    env = dict(os.environ)
    env.pop("LABLOOP_LANG", None)
    env["PYTHONIOENCODING"] = "utf-8"
    env.update(env_extra or {})
    proc = subprocess.run(
        [sys.executable, str(DEV), *args],
        cwd=str(cwd),
        capture_output=True,
        env=env,
        stdin=subprocess.DEVNULL,
    )
    output = proc.stdout.decode("utf-8", errors="replace") + proc.stderr.decode("utf-8", errors="replace")
    return proc.returncode, output


def test_root_and_subcommand_english_help(tmp_path: Path) -> None:
    code, out = run_cli("--lang", "en", "--help", cwd=tmp_path)
    assert code == 0
    assert "Turn a research question" in out
    assert "Print version information." in out
    assert "把研究问题" not in out

    code, out = run_cli("report", "--lang", "en", "--help", cwd=tmp_path)
    assert code == 0
    assert "Also save HTML to the given path" in out
    assert "另存 HTML" not in out

    code, zh = run_cli("--help", cwd=tmp_path)
    assert code == 0 and "把研究问题" in zh


def test_language_precedence_and_invalid_value(tmp_path: Path) -> None:
    (tmp_path / "labloop.toml").write_text('language = "en"\n', encoding="utf-8")
    code, out = run_cli("status", "no-such-study", "--workdir", str(tmp_path / ".labloop"), cwd=tmp_path)
    assert code != 0 and "Study not found" in out

    code, out = run_cli(
        "status",
        "no-such-study",
        "--workdir",
        str(tmp_path / ".labloop"),
        cwd=tmp_path,
        env_extra={"LABLOOP_LANG": "zh"},
    )
    assert code != 0 and "study 不存在" in out

    code, out = run_cli(
        "status",
        "no-such-study",
        "--lang",
        "en",
        "--workdir",
        str(tmp_path / ".labloop"),
        cwd=tmp_path,
        env_extra={"LABLOOP_LANG": "zh"},
    )
    assert code != 0 and "Study not found" in out

    code, out = run_cli("status", "x", "--lang", "fr", cwd=tmp_path)
    assert code != 0 and "Invalid --lang" in out


def test_full_english_cli_and_html_report(tmp_path: Path) -> None:
    workdir = str(tmp_path / ".labloop")
    code, out = run_cli(
        "design",
        "How does batch affect accuracy",
        "--command",
        "echo acc: 0.9 batch={batch}",
        "--metric",
        "accuracy=acc:\\s*([0-9.]+)",
        "--var",
        "batch=8,16,32",
        "--study",
        "batch",
        "--workdir",
        workdir,
        "--lang",
        "en",
        cwd=tmp_path,
    )
    assert code == 0, out
    assert "Study created" in out
    assert "study 已创建" not in out

    code, out = run_cli("auto", "batch", "--yes", "--workdir", workdir, "--lang", "en", cwd=tmp_path)
    assert code == 0, out
    assert "gives the best" in out

    code, out = run_cli("report", "batch", "--workdir", workdir, "--lang", "en", cwd=tmp_path)
    assert code == 0, out

    report_dir = tmp_path / ".labloop" / "studies" / "batch"
    html = (report_dir / "report.html").read_text(encoding="utf-8")
    assert '<html lang="en">' in html
    assert "Experiment setup" in html
    assert "labloop Report" in html
    assert len(re.findall(r"[\u4e00-\u9fff]", html)) == 0

    payload = json.loads((report_dir / "report.json").read_text(encoding="utf-8"))
    assert "gives the best" in payload["rounds"][0]["analysis"]["summary"]
