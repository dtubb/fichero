"""Signing never waits on a Keychain prompt, the appcast deploy names its site, and the feed is never written from a
behind checkout (#8040).

WHY: sign_update with no key file hung on a GUI prompt unattended; `netlify deploy` with no --site deployed to the
wrong site; a stale site checkout dropped the 2026.12.14 item.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RELEASE = ROOT / "scripts/create-github-release.sh"
DEPLOY = ROOT / "scripts/deploy-appcast.sh"
SITE_ID = "10752494-c42a-4963-b17c-49bc58eec585"


def _function(script: Path, name: str) -> str:
    match = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", script.read_text(), re.S | re.M)
    assert match, f"{name} is not defined in {script.name}"
    return match.group(0)


def _exe(path: Path, body: str) -> Path:
    path.write_text("#!/bin/bash\n" + body)
    path.chmod(0o755)
    return path


def _sign(tmp_path: Path, sign_update_body: str, timeout: str = "20") -> subprocess.CompletedProcess:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _exe(bin_dir / "security", 'echo "$@" > "$FAKE_LOG.security"; echo PRIVATE-KEY\n')
    _exe(bin_dir / "sign_update", sign_update_body)
    dmg = tmp_path / "Fichero.dmg"
    dmg.write_bytes(b"dmg")
    account = re.search(r"^SPARKLE_KEYCHAIN_ACCOUNT=\S+$", RELEASE.read_text(), re.M).group(0)
    script = f'set -euo pipefail\n{account}\n{_function(RELEASE, "sparkle_sign")}\nsparkle_sign "{dmg}"\n'
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "SPARKLE_BIN": str(bin_dir),
        "FAKE_LOG": str(tmp_path / "log"),
        "SPARKLE_SIGN_TIMEOUT": timeout,
    }
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env, timeout=60)


def test_sign_update_gets_the_key_through_ed_key_file_from_the_keychain(tmp_path):
    body = (
        'echo "$@" > "$FAKE_LOG.argv"\n'
        '[ "$1" = "--ed-key-file" ] || exit 3\n'
        '[ "$(cat "$2")" = "PRIVATE-KEY" ] || exit 4\n'
        'echo \'sparkle:edSignature="SIG123" length="3"\'\n'
    )
    done = _sign(tmp_path, body)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "SIG123"
    argv = (tmp_path / "log.argv").read_text()
    assert argv.startswith("--ed-key-file ") and argv.strip().endswith("Fichero.dmg")
    assert (tmp_path / "log.security").read_text().strip() == "find-generic-password -s https://sparkle-project.org -a ed25519 -w"


def test_a_sign_update_that_waits_forever_is_ended_with_an_error_that_names_the_keychain(tmp_path):
    done = _sign(tmp_path, "exec sleep 60\n", timeout="1")
    assert done.returncode != 0
    assert "Keychain" in done.stderr and "GUI prompt" in done.stderr and "1s" in done.stderr
    assert done.stdout == ""


def test_a_failing_sign_update_says_so_and_returns_nothing(tmp_path):
    done = _sign(tmp_path, "echo boom >&2; exit 5\n")
    assert done.returncode != 0
    assert "sign_update failed (exit 5)" in done.stderr and "boom" in done.stderr


def test_deploy_appcast_passes_the_tubb_ca_site_id(tmp_path):
    site = tmp_path / "site"
    (site / "apps/fichero").mkdir(parents=True)
    (site / "apps/fichero/appcast.xml").write_text("<rss/>")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    _exe(bin_dir / "npx", "exit 0\n")
    _exe(bin_dir / "netlify", 'echo "$@" > "$FAKE_LOG"\n')
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "FICHERO_SITE_DIR": str(site),
        "FAKE_LOG": str(tmp_path / "netlify.argv"),
    }
    subprocess.run(["bash", str(DEPLOY)], check=True, capture_output=True, env=env, timeout=60)
    assert (tmp_path / "netlify.argv").read_text().split() == ["deploy", "--prod", "--dir", "_site", "--site", SITE_ID]
    assert DEPLOY.read_text().count(SITE_ID) == 1


def _git(cwd: Path, *args: str) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=env).stdout


def _site_pair(tmp_path: Path) -> tuple[Path, Path]:
    origin = tmp_path / "origin.git"
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(origin))
    other = tmp_path / "other"
    _git(tmp_path, "clone", "-q", str(origin), str(other))
    (other / "feed.txt").write_text("one\n")
    _git(other, "add", "."), _git(other, "commit", "-q", "-m", "one"), _git(other, "push", "-q", "origin", "HEAD:main")
    site = tmp_path / "site"
    _git(tmp_path, "clone", "-q", str(origin), str(site))
    return site, other


def _sync(site: Path) -> subprocess.CompletedProcess:
    script = f'set -euo pipefail\nSITE_DIR="{site}"\n{_function(RELEASE, "sync_site_checkout")}\nsync_site_checkout\n'
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60)


def test_a_behind_site_checkout_is_fast_forwarded_before_the_feed_is_written(tmp_path):
    site, other = _site_pair(tmp_path)
    (other / "feed.txt").write_text("two\n")
    _git(other, "commit", "-q", "-am", "two"), _git(other, "push", "-q", "origin", "HEAD:main")
    done = _sync(site)
    assert done.returncode == 0, done.stderr
    assert (site / "feed.txt").read_text() == "two\n"


def test_a_diverged_site_checkout_is_refused_and_left_alone(tmp_path):
    site, other = _site_pair(tmp_path)
    (other / "feed.txt").write_text("remote\n")
    _git(other, "commit", "-q", "-am", "remote"), _git(other, "push", "-q", "origin", "HEAD:main")
    (site / "feed.txt").write_text("local\n")
    _git(site, "commit", "-q", "-am", "local")
    head = _git(site, "rev-parse", "HEAD")
    done = _sync(site)
    assert done.returncode != 0
    assert "cannot fast-forward" in done.stderr
    assert _git(site, "rev-parse", "HEAD") == head


def test_the_sync_runs_before_the_feed_is_written():
    text = RELEASE.read_text()
    assert text.index("sync_site_checkout || exit 1") < text.index('"$ROOT_DIR/scripts/appcast_upsert.py"')
