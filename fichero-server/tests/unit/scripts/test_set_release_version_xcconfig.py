"""Single-sourced app version via Version.xcconfig (#3234).

MARKETING_VERSION / CURRENT_PROJECT_VERSION live ONLY in
fichero/Configs/Version.xcconfig; scripts/set-release-version.sh stamps that
file (never project.pbxproj), and every release-pipeline reader resolves the
value from the xcconfig. These tests pin:

- the stamp round-trips through the xcconfig (unquoted, exact lines);
- the stamp refuses to run if pbxproj version literals reappear (a target
  literal would silently override the xcconfig);
- the real pbxproj carries no version literals and wires the xcconfig via a
  project-level baseConfigurationReference;
- the release scripts read the version from the xcconfig, not raw pbxproj
  greps (which now come back empty);
- the script's --self-check contract keeps passing.
"""

from __future__ import annotations

import pytest

import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPT = REPO_ROOT / "scripts" / "set-release-version.sh"
XCCONFIG = REPO_ROOT / "fichero" / "Configs" / "Version.xcconfig"
PBXPROJ = REPO_ROOT / "fichero" / "fichero.xcodeproj" / "project.pbxproj"


def _make_fixture(tmp_path: Path, pbx_contents: str = "// no version literals\n") -> Path:
    """A minimal repo layout the stamp script can run against."""
    root = tmp_path / "repo"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "set-release-version.sh").write_bytes(SCRIPT.read_bytes())
    (root / "fichero" / "Configs").mkdir(parents=True)
    (root / "fichero" / "Configs" / "Version.xcconfig").write_text(
        "MARKETING_VERSION = 2026.07.01\nCURRENT_PROJECT_VERSION = 2026070101\n",
        encoding="utf-8",
    )
    (root / "fichero" / "fichero.xcodeproj").mkdir(parents=True)
    (root / "fichero" / "fichero.xcodeproj" / "project.pbxproj").write_text(
        pbx_contents, encoding="utf-8"
    )
    (root / "fichero-server").mkdir()
    (root / "fichero-server" / "pyproject.toml").write_text(
        '[tool.briefcase]\nversion = "2026.7.1"\n\n'
        '[tool.fichero.kraken_bundle]\nversion = "7.1.1"\n\n'
        '[project]\nname = "fichero-server"\nversion = "2026.7.1"\n',
        encoding="utf-8",
    )
    (root / "RELEASE_NOTES.md").write_text(
        "## 2026.07.31-beta\n\n- this release\n\n## 2026.07.01\n\n- previous entry\n", encoding="utf-8"
    )
    # The stamp gate (2026-08-27) refuses a version with no CHANGELOG section;
    # an Unreleased section is what it auto-promotes.
    (root / "CHANGELOG.md").write_text(
        "# Changelog\n\n## Unreleased\n\n- pending entry\n", encoding="utf-8"
    )
    return root


def _run_stamp(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(root / "scripts" / "set-release-version.sh"), *args],
        capture_output=True,
        text=True,
        # Skip git tag counting so the fixture needs no git history.
        env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "FICHERO_RELEASE_SEQ": "1"},
        check=False,
    )


@pytest.mark.macos_only(reason='the release stamp uses BSD date')
def test_stamp_round_trips_through_xcconfig(tmp_path: Path) -> None:
    root = _make_fixture(tmp_path)
    result = _run_stamp(root, "2026.07.31", "--beta")
    assert result.returncode == 0, result.stdout + result.stderr

    xcconfig = (root / "fichero" / "Configs" / "Version.xcconfig").read_text(encoding="utf-8")
    lines = xcconfig.splitlines()
    # Exact, UNQUOTED lines — quotes would leak into CFBundleShortVersionString.
    assert "MARKETING_VERSION = 2026.07.31-beta" in lines
    # Build counter (Daniel, 2026-09-02): the date belongs to MARKETING; the
    # build is a plain counter. The fixture's previous value is from the
    # dated-int era, so the first counter stamp resets to 1.
    assert "CURRENT_PROJECT_VERSION = 1" in lines
    assert '"' not in xcconfig

    # The pbxproj is untouched by the stamp.
    pbx = (root / "fichero" / "fichero.xcodeproj" / "project.pbxproj").read_text(encoding="utf-8")
    assert pbx == "// no version literals\n"

    # Engine version moves in lockstep, in PEP 440 form.
    pyproject = (root / "fichero-server" / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version = "2026.7.31b1"' in pyproject

    # The notes already carry this version's section; the stamp leaves them alone.
    notes = (root / "RELEASE_NOTES.md").read_text(encoding="utf-8")
    assert notes == "## 2026.07.31-beta\n\n- this release\n\n## 2026.07.01\n\n- previous entry\n"


def test_the_stamp_never_retitles_an_older_section(tmp_path: Path) -> None:
    root = _make_fixture(tmp_path)
    (root / "RELEASE_NOTES.md").write_text("## 2026.07.01\n\n- previous entry\n", encoding="utf-8")
    before = (root / "fichero" / "Configs" / "Version.xcconfig").read_text(encoding="utf-8")
    result = _run_stamp(root, "2026.07.31")
    assert result.returncode != 0
    assert "no '## 2026.07.31' section" in result.stderr
    assert (root / "RELEASE_NOTES.md").read_text(encoding="utf-8") == "## 2026.07.01\n\n- previous entry\n"
    assert (root / "fichero" / "Configs" / "Version.xcconfig").read_text(encoding="utf-8") == before


def test_print_version_gives_the_version_and_touches_nothing(tmp_path: Path) -> None:
    root = _make_fixture(tmp_path)
    result = _run_stamp(root, "2026.07.31", "--beta", "--print-version")
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout == "2026.07.31-beta\n"
    assert (root / "RELEASE_NOTES.md").read_text(encoding="utf-8").startswith("## 2026.07.31-beta\n")


@pytest.mark.macos_only(reason='the release stamp uses BSD date')
def test_build_counter_increments_from_previous_stamp(tmp_path: Path) -> None:
    """A second stamp in the counter era is previous + 1, never a date."""
    root = _make_fixture(tmp_path)
    (root / "fichero" / "Configs" / "Version.xcconfig").write_text(
        "MARKETING_VERSION = 2026.09.03\nCURRENT_PROJECT_VERSION = 4\n",
        encoding="utf-8",
    )
    (root / "RELEASE_NOTES.md").write_text(
        "## 2026.09.04\n\n- this release\n\n## 2026.09.03\n\n- previous entry\n", encoding="utf-8"
    )
    result = _run_stamp(root, "2026.09.04")
    assert result.returncode == 0, result.stdout + result.stderr
    xcconfig = (root / "fichero" / "Configs" / "Version.xcconfig").read_text(encoding="utf-8")
    assert "CURRENT_PROJECT_VERSION = 5" in xcconfig.splitlines()


def test_stamp_refuses_pbxproj_version_literals(tmp_path: Path) -> None:
    root = _make_fixture(
        tmp_path, pbx_contents="\t\t\t\tMARKETING_VERSION = 2026.07.01;\n"
    )
    (root / "RELEASE_NOTES.md").write_text("## 2026.07.31\n\n- this release\n", encoding="utf-8")
    result = _run_stamp(root, "2026.07.31")
    assert result.returncode != 0
    assert "single source" in result.stderr

    # Refusal means NOTHING was stamped — no half-applied version.
    xcconfig = (root / "fichero" / "Configs" / "Version.xcconfig").read_text(encoding="utf-8")
    assert "MARKETING_VERSION = 2026.07.01" in xcconfig


def test_real_pbxproj_has_no_version_literals_and_wires_the_xcconfig() -> None:
    pbx = PBXPROJ.read_text(encoding="utf-8")
    for setting in ("MARKETING_VERSION = ", "CURRENT_PROJECT_VERSION = "):
        assert setting not in pbx, (
            f"project.pbxproj carries a {setting.strip(' =')} literal; "
            "fichero/Configs/Version.xcconfig is the single source (#3234)"
        )
    # The xcconfig must actually be wired in, or the app would build versionless.
    assert "Version.xcconfig" in pbx
    # Pinned to 6, the real count: the six project-level configs (Debug, Release,
    # Dev/Alpha/Beta Embedded, App Store). The App Store one arrived with 2a44dbb97
    # (#5730) and carries the reference like the rest. Pinned exact, not `>=`:
    # a project config added later without the reference is still caught.
    assert pbx.count("baseConfigurationReference") == 6  # all project-level configs


def test_version_xcconfig_is_unquoted_and_complete() -> None:
    xcconfig = XCCONFIG.read_text(encoding="utf-8")
    settings = dict(
        line.split(" = ", 1)
        for line in xcconfig.splitlines()
        if " = " in line and not line.lstrip().startswith("//")
    )
    # The App Store weak-link flag (#7106) is the one other setting the file carries.
    app_store_flag = "OTHER_LDFLAGS[config=App Store][sdk=macosx*]"
    assert set(settings) == {"MARKETING_VERSION", "CURRENT_PROJECT_VERSION", app_store_flag}
    for key in ("MARKETING_VERSION", "CURRENT_PROJECT_VERSION"):
        value = settings[key]
        assert value == value.strip()
        assert '"' not in value
    assert settings["CURRENT_PROJECT_VERSION"].isdigit()


def test_release_scripts_read_the_version_from_the_xcconfig() -> None:
    """Every pipeline reader resolves the version via Version.xcconfig — a raw
    pbxproj grep now returns empty and would silently ship a versionless
    artifact."""
    readers = [
        "release-all.sh",
        "build-release-dmg.sh",
        "create-github-release.sh",
        "check_version_date.sh",
    ]
    for name in readers:
        text = (REPO_ROOT / "scripts" / name).read_text(encoding="utf-8")
        assert "Configs/Version.xcconfig" in text, f"{name} does not read Version.xcconfig"
        for line in text.splitlines():
            if line.lstrip().startswith("#"):
                continue
            assert not ("MARKETING_VERSION" in line and "pbxproj" in line), (
                f"{name} still greps MARKETING_VERSION out of project.pbxproj: {line!r}"
            )


def test_self_check_contract_still_passes() -> None:
    result = subprocess.run(
        ["bash", str(SCRIPT), "--self-check"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "self-check: PASS" in result.stdout


@pytest.mark.macos_only(reason='the release stamp uses BSD date')
def test_the_stamp_leaves_another_tables_own_version_alone(tmp_path: Path) -> None:
    """A version that is NOT the app's stays put (2026-09-20).

    `[tool.fichero.kraken_bundle]`'s `version` pins the Kraken WHEEL. A bare
    `^version = "<digit>` substitution rewrote it to the app's release version,
    so the release lane tried to install a Kraken that does not exist and the
    DMG's engine would have shipped with no Kraken at all. Only the app's own
    two tables are stamped.
    """
    root = _make_fixture(tmp_path)
    (root / "RELEASE_NOTES.md").write_text("## 2026.09.21\n\n- this release\n", encoding="utf-8")
    result = _run_stamp(root, "2026.09.21")
    assert result.returncode == 0, result.stdout + result.stderr

    pyproject = (root / "fichero-server" / "pyproject.toml").read_text(encoding="utf-8")
    assert 'version = "7.1.1"' in pyproject, "the Kraken wheel pin must survive a release stamp"
    # Both of the app's OWN version lines did move.
    assert pyproject.count('version = "2026.9.21"') == 2, pyproject


def test_a_full_version_argument_stamps_exactly_that_version(tmp_path: Path) -> None:
    """release.nightly.version-always-stamped: FICHERO_RELEASE_VERSION=<ver> is passed as the argument, and a sub-number
    and -beta in it are kept (the forced same-day count of 1 does not win)."""
    root = _make_fixture(tmp_path)
    (root / "RELEASE_NOTES.md").write_text("## 2026.07.31.2-beta\n\n- notes\n", encoding="utf-8")
    result = _run_stamp(root, "2026.07.31.2-beta")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "MARKETING_VERSION = 2026.07.31.2-beta" in (root / "fichero" / "Configs" / "Version.xcconfig").read_text(encoding="utf-8")
    assert 'version = "2026.7.31b2"' in (root / "fichero-server" / "pyproject.toml").read_text(encoding="utf-8")


def test_a_bare_date_takes_the_next_free_same_day_number_and_a_pinned_one_keeps_its_own(tmp_path: Path) -> None:
    """release.nightly.same-day-number: only `.N` or `-beta` pins the sub-number; a bare date counts the day's tags."""
    root = _make_fixture(tmp_path)
    git = ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    subprocess.run([*git, "tag", "v2026.07.31"], check=True)
    (root / "RELEASE_NOTES.md").write_text("## 2026.07.31.2\n\n- notes\n", encoding="utf-8")
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "HOME": str(tmp_path)}
    result = subprocess.run(
        ["bash", str(root / "scripts" / "set-release-version.sh"), "2026.07.31"],
        capture_output=True, text=True, env=env, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    xcconfig = (root / "fichero" / "Configs" / "Version.xcconfig").read_text(encoding="utf-8")
    assert "MARKETING_VERSION = 2026.07.31.2\n" in xcconfig
    # A sub-number in the argument is pinned, whatever the tags say.
    (root / "RELEASE_NOTES.md").write_text("## 2026.07.31.5\n\n- notes\n", encoding="utf-8")
    result = subprocess.run(
        ["bash", str(root / "scripts" / "set-release-version.sh"), "2026.07.31.5"],
        capture_output=True, text=True, env=env, check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "MARKETING_VERSION = 2026.07.31.5\n" in (root / "fichero" / "Configs" / "Version.xcconfig").read_text(encoding="utf-8")


def test_a_pinned_version_is_stamped_by_both_release_scripts() -> None:
    """The 'operator controls version, not auto-stamping' path is gone: a pinned version calls the stamp with it."""
    for name in ("release-all.sh", "build-release-dmg.sh"):
        text = (REPO_ROOT / "scripts" / name).read_text(encoding="utf-8")
        assert "operator controls" not in text and "not auto-stamping" not in text, name
        assert 'STAMP_ARGS+=("$FICHERO_RELEASE_VERSION")' in text, name


def test_release_all_passes_skip_app_build_to_the_dmg_stage_and_keeps_the_staged_build_number() -> None:
    """release.nightly.resume-from-stage: a resumed run packages the staged app, never rebuilds it."""
    text = (REPO_ROOT / "scripts" / "release-all.sh").read_text(encoding="utf-8")
    assert "--skip-app-build) SKIP_APP_BUILD=true" in text
    assert 'DMG_ARGS+=(--skip-app-build)' in text
    assert '"$SKIP_APP_BUILD" = true ]; then\n  export FICHERO_BUILD_NUMBER="${FICHERO_BUILD_NUMBER:-$(project_setting CURRENT_PROJECT_VERSION)}"' in text
