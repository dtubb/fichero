"""The `codex` provider (#8125): a [models] role on `{ provider = "codex", model = "<codex model>" }` is run by `codex exec`, a
non-interactive Codex CLI run. A review role runs it read-only in the review's checkout and answers in the text the other reviewers
give (the last line READY or not). Codex's login lives in CODEX_HOME (default `~/.codex` of the user the loop runs as); this module
never copies or creates it, and a role without a login is a Question for a person, never a fallback. Codex on a ChatGPT plan has
no per-token price: a run is one cost row with calls and seconds, price 0, plan "chatgpt". Imports nothing from the engine."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from fichero_builder import cli_worker, journal, models

PROVIDER = "codex"
TIMEOUT_S = 1800  # one review group; a run past it is a NOT READY with the reason, never a hang


def home() -> Path:
    return Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")


def require_login() -> None:
    """models.Question unless Codex is logged in under CODEX_HOME (its auth.json is there)."""
    if not (home() / "auth.json").is_file():
        raise models.Question(f"provider 'codex' has no login under {home()}: a person runs `codex login` there as the loop's user; nothing is copied or created for it")


def review_argv(model: str, tree: str, out: str, cfg: dict | None = None) -> list[str]:
    """The prompt goes in on stdin (a range's diff is over the argument limit); the last message lands in `out`. Built by cli_worker.argv."""
    return cli_worker.argv(PROVIDER, model, "-", cfg, sandbox="read-only", before=("-C", tree, "-o", out))


def env() -> dict[str, str]:
    """Codex can use a shell: it gets PATH, HOME, CODEX_HOME and TMPDIR, never the loop's whole environment."""
    return {k: os.environ[k] for k in ("PATH", "HOME", "CODEX_HOME", "TMPDIR") if k in os.environ}


def _run(argv: list[str], stdin: str | None, cwd: str, timeout: int) -> subprocess.CompletedProcess:
    return subprocess.run(argv, input=stdin, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env())  # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-tainted-env-args.dangerous-subprocess-use-tainted-env-args -- argv is the harness.toml bin plus the role model, our own paths and the review prompt, no shell, env is the four-key allowlist (#8188)


_COPIES: dict[str, str] = {}


def read_only_copy(tree: str) -> str:
    """One copy of the checkout per tree for the whole process, with no `.git`, owner-only and no write bits (agy has no read-only mode); symlinks
    stay links. Made on the first Antigravity review, reused by the next, removed by drop_copies()."""
    if tree not in _COPIES:
        copy = tempfile.mkdtemp(prefix="review-agy-", dir=os.path.dirname(tree))  # beside the review tree, under a prefix `builder sweep-scratch` matches
        try:
            shutil.copytree(tree, copy, dirs_exist_ok=True, symlinks=True, ignore=shutil.ignore_patterns(".git"))
            for root, dirs, files in os.walk(copy):
                for n in dirs + files:
                    path = os.path.join(root, n)
                    if not os.path.islink(path):
                        os.chmod(path, 0o500 if os.path.isdir(path) else 0o400)
            os.chmod(copy, 0o500)
        except BaseException:  # a half copy is removed, never kept for the next group
            _rm(copy)
            raise
        _COPIES[tree] = copy
    return _COPIES[tree]


def _rm(copy: str) -> None:
    for root, dirs, _files in os.walk(copy):
        for n in dirs:
            if not os.path.islink(os.path.join(root, n)):  # a kept link to a directory must not move the mode of its target
                os.chmod(os.path.join(root, n), 0o755)
    os.chmod(copy, 0o755)
    shutil.rmtree(copy, ignore_errors=True)


def drop_copies() -> None:
    while _COPIES:
        _rm(_COPIES.popitem()[1])


def agy_review(model: str, tree: str, prompt: str, task: str, timeout: int = TIMEOUT_S, cfg: dict | None = None) -> subprocess.CompletedProcess:
    """One review by the Antigravity CLI (`agy --print <prompt> --sandbox`) run in a read-only copy (read_only_copy) of the checkout without `.git`; stdout is its answer. A non-zero exit, a timeout or
    an empty answer is a failed run the rotation hands to the next reviewer. One cost row. ponytail: the prompt is an argument, so a
    diff over the OS argument limit fails the run loudly (E2BIG) and the rotation moves on."""
    started = time.time()
    try:
        copy = read_only_copy(tree)  # in the try: a failed copy is a failed run (127) the rotation hands on
        argv = cli_worker.argv("antigravity", model, prompt.replace(f"TREE: {tree}\n", f"TREE: {copy}\n"), cfg)  # the reviewer is told the copy is the TREE
        r = _run(argv, None, copy, timeout)
        res = subprocess.CompletedProcess(["agy"], r.returncode, r.stdout, r.stderr)
        if not r.stdout.strip() and not r.returncode:
            res.returncode, res.stdout = 1, "agy wrote no answer"
    except subprocess.TimeoutExpired:
        res = subprocess.CompletedProcess(["agy"], 124, f"agy timed out after {timeout} s", "")
    except OSError as e:
        res = subprocess.CompletedProcess(["agy"], 127, f"agy could not start: {e}", "")
    journal.append("cost", task=task, model=model, provider="antigravity", plan="subscription", usd=0, calls=1, seconds=int(time.time() - started))
    return res


def review(model: str, tree: str, prompt: str, task: str, timeout: int = TIMEOUT_S, cfg: dict | None = None) -> subprocess.CompletedProcess:
    """Run one review; the returned `stdout` is Codex's last message, `returncode` non-zero when it failed or timed out. One cost row."""
    require_login()
    started = time.time()
    with tempfile.TemporaryDirectory(prefix="codex-out-", dir=os.environ.get("TMPDIR") or None) as d:
        out = Path(d) / "last.txt"
        argv = review_argv(model, tree, str(out), cfg)
        try:
            r = _run(argv, prompt, tree, timeout)
            text = out.read_text() if out.is_file() else ""
            res = subprocess.CompletedProcess([PROVIDER], r.returncode, text or r.stdout, r.stderr)
            if not text.strip() and not r.returncode:
                res.returncode = 1
                res.stdout = "codex wrote no final message"
        except subprocess.TimeoutExpired:
            res = subprocess.CompletedProcess([PROVIDER], 124, f"codex timed out after {timeout} s", "")
    journal.append("cost", task=task, model=model, provider=PROVIDER, plan="chatgpt", usd=0, calls=1, seconds=int(time.time() - started))
    return res
