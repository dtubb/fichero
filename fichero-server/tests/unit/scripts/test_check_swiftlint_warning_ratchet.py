"""The SwiftLint warning-count ratchet guardrail FIRES (#4446).

Guardrails must match granularity: every rule ships with a fixture proving it
fires. Running the real `swiftlint` binary against a synthetic Swift tree
would be slow and would depend on whatever rules happen to be installed —
instead these tests monkeypatch `_run_swiftlint` (white-box import) to return
canned violation lists, exercising the ratchet logic itself: ~30 lines from
"here are N warnings" to pass/fail/tighten, independent of SwiftLint's own
behavior. The one real-binary integration point (missing SWIFT_SRC -> BLIND; a
missing `swiftlint` on PATH -> a `not run:` row) is also covered, and
fichero-server/tests/unit/scripts/test_guardrails_fail_on_missing_input.py
(#4382) separately proves this script fails in a genuinely empty tree end to
end, real subprocess included.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPT = REPO_ROOT / "scripts" / "check_swiftlint_warning_ratchet.py"


def _import_script():
    spec = importlib.util.spec_from_file_location("check_swiftlint_warning_ratchet", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _seed_baseline(path: Path, count: int) -> None:
    path.write_text(
        json.dumps({"swift.lint_warnings": {"count": count, "note": "seed"}}),
        encoding="utf-8",
    )


def _violations(*rule_ids: str) -> list[dict]:
    """One Warning-severity violation per rule_id given, e.g. two of the same
    rule: `_violations("todo", "todo")`."""
    return [{"severity": "Warning", "rule_id": rule_id} for rule_id in rule_ids]


class TestRatchetFires:
    def test_more_warnings_than_best_fires(self, tmp_path, monkeypatch):
        module = _import_script()
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo", "todo", "line_length"))
        baseline = tmp_path / "baseline.json"
        _seed_baseline(baseline, count=1)
        rc = module.main(["--baseline", str(baseline)])
        assert rc == 1

    def test_one_more_warning_is_still_a_regression(self, tmp_path, monkeypatch):
        """No tolerance: unlike a timing, SwiftLint is deterministic over a
        fixed tree, so one extra warning is never explained by the machine."""
        module = _import_script()
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo", "todo"))
        baseline = tmp_path / "baseline.json"
        _seed_baseline(baseline, count=1)
        rc = module.main(["--baseline", str(baseline)])
        assert rc == 1

    def test_the_regression_does_not_become_the_new_baseline(self, tmp_path, monkeypatch):
        module = _import_script()
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo", "todo", "todo"))
        baseline = tmp_path / "baseline.json"
        _seed_baseline(baseline, count=1)
        module.main(["--baseline", str(baseline)])
        assert json.loads(baseline.read_text())["swift.lint_warnings"]["count"] == 1

    def test_the_worst_rule_is_named_in_the_failure_output(self, tmp_path, monkeypatch, capsys):
        module = _import_script()
        monkeypatch.setattr(
            module, "_run_swiftlint",
            lambda: _violations("file_length", "file_length", "file_length", "todo"),
        )
        baseline = tmp_path / "baseline.json"
        _seed_baseline(baseline, count=1)
        module.main(["--baseline", str(baseline)])
        out = capsys.readouterr().out
        assert "file_length" in out
        assert out.index("file_length") < out.index("todo")


class TestRatchetPasses:
    def test_fewer_warnings_tightens_the_bar(self, tmp_path, monkeypatch):
        module = _import_script()
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo"))
        baseline = tmp_path / "baseline.json"
        _seed_baseline(baseline, count=10)
        rc = module.main(["--baseline", str(baseline)])
        assert rc == 0
        assert json.loads(baseline.read_text())["swift.lint_warnings"]["count"] == 1

    def test_the_tightened_bar_is_then_enforced(self, tmp_path, monkeypatch):
        module = _import_script()
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo"))
        baseline = tmp_path / "baseline.json"
        _seed_baseline(baseline, count=10)
        module.main(["--baseline", str(baseline)])  # tightens to 1
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo", "todo"))  # 2, was fine before
        rc = module.main(["--baseline", str(baseline)])
        assert rc == 1

    def test_an_equal_count_passes_without_rewriting(self, tmp_path, monkeypatch):
        module = _import_script()
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo", "todo"))
        baseline = tmp_path / "baseline.json"
        _seed_baseline(baseline, count=2)
        rc = module.main(["--baseline", str(baseline)])
        assert rc == 0
        assert json.loads(baseline.read_text())["swift.lint_warnings"]["note"] == "seed"

    def test_errors_are_not_counted_as_warnings(self, tmp_path, monkeypatch):
        """swiftlint's own exit code already gates on errors elsewhere
        (scripts/verify_all.sh's plain `swiftlint lint` step) — this ratchet
        must count only Warning-severity entries, not Error ones."""
        module = _import_script()
        monkeypatch.setattr(
            module, "_run_swiftlint",
            lambda: _violations("todo") + [{"severity": "Error", "rule_id": "force_cast"}],
        )
        baseline = tmp_path / "baseline.json"
        _seed_baseline(baseline, count=1)
        rc = module.main(["--baseline", str(baseline)])
        assert rc == 0  # 1 warning, matches baseline — the Error is ignored here

    def test_first_run_sets_the_baseline(self, tmp_path, monkeypatch):
        module = _import_script()
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo", "line_length"))
        baseline = tmp_path / "baseline.json"
        rc = module.main(["--baseline", str(baseline)])
        assert rc == 0
        assert json.loads(baseline.read_text())["swift.lint_warnings"]["count"] == 2


class TestUpdateBaseline:
    def test_update_baseline_records_the_measured_count_unconditionally(self, tmp_path, monkeypatch):
        module = _import_script()
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo", "todo", "todo"))
        baseline = tmp_path / "baseline.json"
        _seed_baseline(baseline, count=1)  # smaller than the new measurement
        rc = module.main(["--baseline", str(baseline), "--update-baseline"])
        assert rc == 0
        assert json.loads(baseline.read_text())["swift.lint_warnings"]["count"] == 3

    def test_update_baseline_creates_the_default_baseline_from_scratch(self, tmp_path, monkeypatch):
        """The real bug this guards against: --update-baseline with no
        --baseline flag is exactly how a fresh default baseline gets created
        (this is how scripts/swiftlint_warning_baseline.json itself was
        seeded) — the "default baseline must exist" BLIND check must not
        block its own creation mechanism."""
        module = _import_script()
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo"))
        default_baseline = tmp_path / "does-not-exist-yet.json"
        monkeypatch.setattr(module, "DEFAULT_BASELINE", default_baseline)
        rc = module.main(["--update-baseline"])
        assert rc == 0
        assert json.loads(default_baseline.read_text())["swift.lint_warnings"]["count"] == 1


class TestGoingBlind:
    def test_swiftlint_missing_from_path_is_a_not_run_row(self, tmp_path, monkeypatch, capsys):
        module = _import_script()
        monkeypatch.setattr(module.shutil, "which", lambda _name: None)
        r_baseline = tmp_path / "baseline.json"
        _seed_baseline(r_baseline, count=1)
        rc = module.main(["--baseline", str(r_baseline)])
        assert rc == 0
        assert capsys.readouterr().out.startswith("not run: check_swiftlint_warning_ratchet")

    def test_swiftlint_missing_from_path_is_a_not_run_row_for_since_too(self, monkeypatch, capsys):
        module = _import_script()
        monkeypatch.setattr(module.shutil, "which", lambda _name: None)
        monkeypatch.setattr(module, "run_since", lambda _base: module._swiftlint_binary())
        assert module.main(["--since", "main"]) == 0
        assert "not run:" in capsys.readouterr().out

    def test_missing_swift_source_tree_is_blind(self, tmp_path, monkeypatch):
        module = _import_script()
        monkeypatch.setattr(module, "SWIFT_SRC", tmp_path / "does-not-exist")
        r_baseline = tmp_path / "baseline.json"
        _seed_baseline(r_baseline, count=1)
        rc = module.main(["--baseline", str(r_baseline)])
        assert rc == module.BLIND_EXIT_CODE

    def test_unparseable_swiftlint_output_is_blind(self, tmp_path, monkeypatch):
        """Synthesize the exact violation: something that looks like it ran
        but produced garbage — must not be silently treated as 0 warnings."""
        module = _import_script()

        def _boom():
            raise module.Blind("swiftlint produced unparseable output")

        monkeypatch.setattr(module, "_run_swiftlint", _boom)
        r_baseline = tmp_path / "baseline.json"
        _seed_baseline(r_baseline, count=1)
        rc = module.main(["--baseline", str(r_baseline)])
        assert rc == module.BLIND_EXIT_CODE

    def test_a_corrupt_baseline_is_blind_not_a_silent_reset(self, tmp_path, monkeypatch):
        module = _import_script()
        monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo"))
        baseline = tmp_path / "baseline.json"
        baseline.write_text("{ not json", encoding="utf-8")
        rc = module.main(["--baseline", str(baseline)])
        assert rc == module.BLIND_EXIT_CODE

    def test_default_baseline_missing_is_blind_not_a_silent_pass(self, tmp_path, monkeypatch):
        """The exact scenario test_guardrails_fail_on_missing_input.py
        (#4382) checks: this script alone in an empty directory, so its
        committed default baseline genuinely doesn't exist."""
        module = _import_script()
        monkeypatch.setattr(module, "DEFAULT_BASELINE", tmp_path / "does-not-exist.json")
        rc = module.main([])
        assert rc == module.BLIND_EXIT_CODE


def _since_repo(tmp_path, module, monkeypatch):
    """A small git repo with the one root config and an item branch off `main`."""
    repo = tmp_path / "repo"
    (repo / "fichero" / "fichero").mkdir(parents=True)
    (repo / ".swiftlint.yml").write_text(
        "included:\n  - fichero/fichero\nexcluded:\n  - fichero/fichero/Excluded\n"
        "line_length:\n  warning: 40\n  error: 200\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(module, "ROOT", repo)

    def git(*args):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
            cwd=repo, check=True, capture_output=True,
        )

    (repo / "fichero" / "fichero" / "A.swift").write_text(f"let longNameOne = {'1' * 40}\n", encoding="utf-8")
    git("init", "-b", "main")
    git("add", ".")
    git("commit", "-m", "base")
    git("checkout", "-b", "item")
    return repo, git


class TestSince:
    """The real binary and real git: what --since compares is exactly what monkeypatching would hide."""

    @staticmethod
    def _module_or_skip():
        import pytest

        if shutil.which("swiftlint") is None:
            pytest.skip("swiftlint not installed")
        return _import_script()

    def test_a_warning_the_item_adds_fails_it(self, tmp_path, monkeypatch, capsys):
        module = self._module_or_skip()
        repo, git = _since_repo(tmp_path, module, monkeypatch)
        (repo / "fichero" / "fichero" / "B.swift").write_text(f"let longNameTwo = {'2' * 40}\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-m", "adds one")
        assert module.main(["--since", "main"]) == 1
        assert "line_length" in capsys.readouterr().out

    def test_moving_a_warning_to_a_new_file_passes(self, tmp_path, monkeypatch):
        module = self._module_or_skip()
        repo, git = _since_repo(tmp_path, module, monkeypatch)
        git("mv", "fichero/fichero/A.swift", "fichero/fichero/Moved.swift")
        git("commit", "-m", "moves it")
        assert module.main(["--since", "main"]) == 0

    def test_an_item_touching_an_over_limit_file_without_adding_passes(self, tmp_path, monkeypatch):
        module = self._module_or_skip()
        repo, git = _since_repo(tmp_path, module, monkeypatch)
        source = repo / "fichero" / "fichero" / "A.swift"
        source.write_text(source.read_text(encoding="utf-8") + "let short = 1\n", encoding="utf-8")
        git("commit", "-am", "touches it")
        assert module.main(["--since", "main"]) == 0

    def test_it_never_touches_the_baseline(self, tmp_path, monkeypatch):
        module = self._module_or_skip()
        _since_repo(tmp_path, module, monkeypatch)
        baseline = tmp_path / "baseline.json"
        _seed_baseline(baseline, count=1)
        monkeypatch.setattr(module, "DEFAULT_BASELINE", baseline)
        before = baseline.read_text(encoding="utf-8")
        assert module.main(["--since", "main"]) == 0
        assert baseline.read_text(encoding="utf-8") == before

    def test_loosening_a_threshold_in_the_same_item_does_not_hide_a_warning(self, tmp_path, monkeypatch):
        module = self._module_or_skip()
        repo, git = _since_repo(tmp_path, module, monkeypatch)
        root = repo / ".swiftlint.yml"
        root.write_text(root.read_text(encoding="utf-8").replace("warning: 40", "warning: 180"), encoding="utf-8")
        (repo / "fichero" / "fichero" / "B.swift").write_text(f"let longNameTwo = {'2' * 40}\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-m", "adds one and raises the limit")
        assert module.main(["--since", "main"]) == 1

    def test_disabling_a_rule_in_the_same_item_does_not_hide_a_warning(self, tmp_path, monkeypatch):
        module = self._module_or_skip()
        repo, git = _since_repo(tmp_path, module, monkeypatch)
        root = repo / ".swiftlint.yml"
        root.write_text(root.read_text(encoding="utf-8") + "disabled_rules:\n  - line_length\n", encoding="utf-8")
        (repo / "fichero" / "fichero" / "B.swift").write_text(f"let longNameTwo = {'2' * 40}\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-m", "adds one and disables the rule")
        assert module.main(["--since", "main"]) == 1

    def test_an_added_inline_disable_fails_the_item(self, tmp_path, monkeypatch, capsys):
        module = self._module_or_skip()
        repo, git = _since_repo(tmp_path, module, monkeypatch)
        (repo / "fichero" / "fichero" / "B.swift").write_text(
            f"// swiftlint:disable:next line_length\nlet longNameTwo = {'2' * 40}\n", encoding="utf-8"
        )
        git("add", ".")
        git("commit", "-m", "adds one under a disable")
        assert module.main(["--since", "main"]) == 1
        assert "swiftlint:disable" in capsys.readouterr().out

    def test_an_item_only_touching_excluded_files_passes(self, tmp_path, monkeypatch):
        module = self._module_or_skip()
        repo, git = _since_repo(tmp_path, module, monkeypatch)
        excluded = repo / "fichero" / "fichero" / "Excluded"
        excluded.mkdir()
        (excluded / "X.swift").write_text("let short = 1\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-m", "excluded only")
        assert module.main(["--since", "main"]) == 0

    def test_a_warning_the_item_adds_in_the_core_package_fails_it(self, tmp_path, monkeypatch, capsys):
        """#8260: the package's Sources are in the one config's `included`, so a warning added there counts."""
        module = self._module_or_skip()
        repo, git = _since_repo(tmp_path, module, monkeypatch)
        root = repo / ".swiftlint.yml"
        root.write_text(root.read_text(encoding="utf-8").replace(
            "  - fichero/fichero\n", "  - fichero/fichero\n  - fichero/fichero-core/Sources\n", 1), encoding="utf-8")
        git("commit", "-am", "the config includes the package")
        git("checkout", "-b", "core-item")
        core = repo / "fichero" / "fichero-core" / "Sources" / "FicheroCore"
        core.mkdir(parents=True)
        (core / "C.swift").write_text(f"let longNameCore = {'3' * 40}\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-m", "adds one in the package")
        assert module.main(["--since", "item"]) == 1
        assert "line_length" in capsys.readouterr().out

    def test_a_timeout_is_blind_not_a_fired_ratchet(self, tmp_path, monkeypatch):
        module = self._module_or_skip()
        repo, git = _since_repo(tmp_path, module, monkeypatch)
        (repo / "fichero" / "fichero" / "B.swift").write_text("let short = 1\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-m", "adds a file")
        real_run = subprocess.run

        def times_out_on_swiftlint(args, **kwargs):
            if "lint" in args:
                raise subprocess.TimeoutExpired(args, 1)
            return real_run(args, **kwargs)

        monkeypatch.setattr(module.subprocess, "run", times_out_on_swiftlint)
        assert module.main(["--since", "main"]) == module.BLIND_EXIT_CODE

    def test_a_tar_failure_is_blind_not_a_fired_ratchet(self, tmp_path, monkeypatch):
        module = self._module_or_skip()
        repo, git = _since_repo(tmp_path, module, monkeypatch)
        (repo / "fichero" / "fichero" / "B.swift").write_text("let short = 1\n", encoding="utf-8")
        git("add", ".")
        git("commit", "-m", "adds a file")
        real_run = subprocess.run

        def tar_fails(args, **kwargs):
            if args[0] == "tar":
                raise subprocess.CalledProcessError(1, args)
            return real_run(args, **kwargs)

        monkeypatch.setattr(module.subprocess, "run", tar_fails)
        assert module.main(["--since", "main"]) == module.BLIND_EXIT_CODE

    def test_an_unknown_base_is_blind_not_a_pass(self, tmp_path, monkeypatch):
        module = self._module_or_skip()
        _since_repo(tmp_path, module, monkeypatch)
        assert module.main(["--since", "no-such-branch"]) == module.BLIND_EXIT_CODE


def test_the_gate_and_verify_all_run_since():
    """Only a check somewhere that people look can fail an item: #5995 grew because the plain one could not."""
    for script in ("verify_all.sh", "gate"):
        text = (REPO_ROOT / "scripts" / script).read_text(encoding="utf-8")
        assert "check_swiftlint_warning_ratchet.py --since origin/integration" in text, script


class TestTheRealBinaryIntegration:
    """One test that actually shells out to `swiftlint`, so a change to its
    JSON reporter's field names (the one thing the monkeypatched tests above
    cannot catch) is still caught. Skips gracefully if swiftlint isn't
    installed — CI and every contributor's machine that runs the Swift gate
    has it, but this Python test suite alone should not require it."""

    def test_real_swiftlint_against_the_actual_repo_returns_a_plausible_count(self):
        if shutil.which("swiftlint") is None:
            import pytest
            pytest.skip("swiftlint not installed")
        module = _import_script()
        try:
            count, top_rules = module.measure()
        except module.Blind as blind:
            if "sourcekitd" in str(blind).lower():  # a Mac with no Xcode toolchain (the M4) cannot run swiftlint at all
                import pytest
                pytest.skip(f"swiftlint cannot load SourceKit here: {str(blind)[:120]}")
            raise
        assert count >= 0
        assert isinstance(top_rules, list)


def test_json_writes_the_count_and_per_rule_counts_for_the_warnings_list(tmp_path, monkeypatch):
    """#6610: `--json <out>` and nothing else: the ranked warnings list reads the per-rule counts."""
    module = _import_script()
    monkeypatch.setattr(module, "_run_swiftlint", lambda: _violations("todo", "todo", "line_length"))
    baseline, out = tmp_path / "baseline.json", tmp_path / "out.json"
    _seed_baseline(baseline, count=3)
    assert module.main(["--baseline", str(baseline), "--json", str(out)]) == 0
    assert json.loads(out.read_text()) == {"count": 3, "rules": [{"rule": "todo", "count": 2}, {"rule": "line_length", "count": 1}]}


def test_the_xcode_lint_phase_holds_lines_to_140(tmp_path):
    """The Xcode phase runs `swiftlint lint --config "$SRCROOT/../.swiftlint.yml"` from fichero/, which turns
    off nested configs: the root config alone must set line_length 140, not SwiftLint's default 120."""
    import pytest

    if shutil.which("swiftlint") is None:
        pytest.skip("swiftlint not installed")
    sources = tmp_path / "fichero" / "fichero"
    sources.mkdir(parents=True)
    shutil.copy(REPO_ROOT / ".swiftlint.yml", tmp_path / ".swiftlint.yml")

    def line_length_hits(width: int) -> int:
        (sources / "A.swift").write_text(f"let value = \"{'x' * (width - 15)}\"\n", encoding="utf-8")
        result = subprocess.run(
            ["swiftlint", "lint", "--quiet", "--no-cache", "--reporter", "json", "--config", "../.swiftlint.yml"],
            cwd=tmp_path / "fichero", capture_output=True, text=True, timeout=120,
        )
        return sum(v["rule_id"] == "line_length" for v in json.loads(result.stdout))

    assert line_length_hits(130) == 0
    assert line_length_hits(150) == 1
