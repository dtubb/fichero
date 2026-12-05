"""scripts/check_crypto_policy.py: a new weak use fails, an allowlisted one passes, a removed one must lower the count."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_crypto_policy.py"
_spec = importlib.util.spec_from_file_location("check_crypto_policy", SCRIPT)
policy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(policy)

FIXTURE = "from cryptography.hazmat.primitives.asymmetric import ec\n\nkey = ec.generate_private_key(ec.SECP256R1())\n"
NOT_LISTED = "is not in docs/contributor_manual/specs/transport/crypto-policy-allowlist.json (allowed 0, found 1)"
NOT_LOWERED = "allowlisted 1 time(s) but found 0: lower the count in docs/contributor_manual/specs/transport/crypto-policy-allowlist.json"


def _repo(tmp_path: Path, source: str, entries: list[dict]) -> tuple[Path, Path]:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "site.py").write_text(source)
    subprocess.run(["git", "add", "site.py"], cwd=tmp_path, check=True)
    allow = tmp_path / "allow.json"
    allow.write_text(json.dumps(entries))
    return tmp_path, allow


def _entry(count: int, reason: str = "a fixture") -> dict:
    return {"file": "site.py", "pattern": "SECP" "256R1", "count": count, "reason": reason}


def test_new_p256_use_fails_naming_file_and_line(tmp_path):
    root, allow = _repo(tmp_path, FIXTURE, [])
    assert policy.problems(root, allow) == [f"site.py:3: SECP" f"256R1 {NOT_LISTED}"]


def test_allowlisted_use_passes(tmp_path):
    root, allow = _repo(tmp_path, FIXTURE, [_entry(1)])
    assert policy.problems(root, allow) == []


def test_removed_site_without_lowering_the_count_fails(tmp_path):
    root, allow = _repo(tmp_path, "key = None\n", [_entry(1)])
    assert policy.problems(root, allow) == [f"site.py: SECP" f"256R1 {NOT_LOWERED}"]


def test_second_use_beyond_the_count_fails(tmp_path):
    root, allow = _repo(tmp_path, FIXTURE + FIXTURE, [_entry(1)])
    assert len(policy.problems(root, allow)) == 1


def test_entry_without_reason_is_refused(tmp_path):
    root, allow = _repo(tmp_path, FIXTURE, [_entry(1, reason=" ")])
    try:
        policy.problems(root, allow)
    except SystemExit as e:
        assert "no reason" in str(e)
    else:
        raise AssertionError("an allowlist entry without a reason was accepted")


def test_the_repository_is_clean_against_its_allowlist():
    assert policy.problems(policy.ROOT, policy.ALLOWLIST) == []
