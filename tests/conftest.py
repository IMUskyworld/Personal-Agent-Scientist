from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:  # pragma: no cover
    sys.path.insert(0, str(SRC))


@pytest.fixture(autouse=True)
def _reset_language(monkeypatch: pytest.MonkeyPatch):
    from labloop.i18n import set_language

    monkeypatch.delenv("LABLOOP_LANG", raising=False)
    set_language("zh")
    yield
    set_language("zh")
