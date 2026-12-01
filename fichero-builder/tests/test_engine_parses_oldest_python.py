"""Every engine .py parses under the oldest supported Python, so CodeQL's extractor can read it.

WHY: CodeQL reported a parse error on media/geo.py; the guard names any file the oldest supported Python rejects.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _script():
    spec = importlib.util.spec_from_file_location("check_engine_parses", ROOT / "scripts/check_engine_parses_oldest_python.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_engine_parses_under_oldest_python():
    s = _script()
    assert s.unparsable(s.SRC, s.oldest_minor()) == []


def test_a_file_newer_syntax_is_named(tmp_path):
    s = _script()
    (tmp_path / "ok.py").write_text("x = 1\n")
    (tmp_path / "new.py").write_text("type X = int\n")
    bad = s.unparsable(tmp_path, 11)
    assert len(bad) == 1 and "new.py" in bad[0]
