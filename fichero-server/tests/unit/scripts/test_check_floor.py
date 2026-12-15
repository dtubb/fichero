"""code-org.dead.waiver: an allowlist entry carries a written reason or the check refuses it."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
import _check_floor  # noqa: E402


def test_every_entry_with_a_reason_passes():
    assert _check_floor.require_reasoned_allowlist({"a.py": "kept for the plugin loader"}, "dead-file waivers") is None


def test_an_empty_or_blank_reason_exits_1_naming_the_entry(capsys):
    for reason in ("", "   "):
        with pytest.raises(SystemExit) as e:
            _check_floor.require_reasoned_allowlist({"a.py": "ok reason", "b.py": reason}, "dead-file waivers")
        assert e.value.code == 1
        err = capsys.readouterr().err
        assert "b.py" in err and "a.py" not in err


def test_an_entry_with_no_reason_at_all_exits_1():
    with pytest.raises(SystemExit) as e:
        _check_floor.require_reasoned_allowlist({"a.py": None}, "dead-file waivers")  # type: ignore[dict-item]
    assert e.value.code == 1
