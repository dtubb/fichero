"""Every guard that holds a waiver -> reason dict refuses a blank reason (code-org.dead.waiver)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parents[4] / "scripts"
GUARDS = [('check_comment_hygiene', 'KNOWN_VIOLATIONS'), ('check_native_controls', 'KNOWN_VIOLATIONS'), ('check_no_emoji_sf_symbols', 'KNOWN_VIOLATIONS'), ('check_openapi_shadow_types', 'KNOWN_VIOLATIONS'), ('check_observer_pattern', 'KNOWN_VIOLATIONS'), ('check_model_download_location', 'KNOWN_VIOLATIONS'), ('check_no_hardcoded_engine_base', 'REMOTE_ALLOWLIST'), ('check_python_comment_hygiene', 'KNOWN_VIOLATIONS'), ('check_service_consistency', 'KNOWN_VIOLATIONS'), ('check_swift_hand_rolled_urls', 'KNOWN_VIOLATIONS'), ('check_test_userdefaults_isolation', 'ALLOWLIST'), ('check_view_endpoint_access', 'KNOWN_VIOLATIONS'), ('check_xcode_registration', 'KNOWN_VIOLATIONS'), ('check_folder_organization', 'KNOWN_SHARED_STATE'), ('check_dead_files', 'KNOWN_VIOLATIONS'), ('check_feature_flags', 'KNOWN_VIOLATIONS'), ('check_appkit_imports', 'KNOWN_VIOLATIONS')]


def _load(name: str):
    sys.path.insert(0, str(_SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location(name, _SCRIPTS / f"{name}.py")
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.remove(str(_SCRIPTS))


@pytest.mark.parametrize(("name", "attr"), GUARDS)
def test_guard_refuses_a_waiver_with_no_reason(name, attr, monkeypatch):
    mod = _load(name)
    monkeypatch.setattr(mod, attr, {"some::key": " "})
    monkeypatch.setattr(sys, "argv", [f"{name}.py"])
    args = ([],) if name == "check_no_hardcoded_engine_base" else ()
    with pytest.raises(SystemExit) as exc:
        mod.main(*args)
    assert exc.value.code == 1
