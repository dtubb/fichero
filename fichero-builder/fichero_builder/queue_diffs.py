"""Diff identity helpers: patch-ids of a diff file and of each file's section, the files a refusal or an approve names (moved out of queue.py, #9194; queue re-exports every name)."""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path


def patch_id(diff_path: str) -> str:
    """The content identity of a diff file (`git patch-id --stable`: line numbers and index lines left out); '' when unreadable or empty.
    An approval bound to it holds at any head whose diff of the same files is the same (2026-11-11: alerts 539/543 re-asked for one diff)."""
    try:
        text = Path(diff_path).read_bytes()
    except OSError:
        return ""
    if not text.strip():
        return ""
    r = subprocess.run(["git", "patch-id", "--stable"], input=text, capture_output=True)
    return r.stdout.decode().split(" ")[0] if r.returncode == 0 and r.stdout else hashlib.sha256(text).hexdigest()


def diff_sections(diff_path: str) -> dict:
    """{path: that file's own section of a diff file}; {} when unreadable."""
    try:
        text = Path(diff_path).read_text(errors="replace")
    except OSError:
        return {}
    return {m.group(1): sec for sec in re.split(r"(?m)^(?=diff --git )", text) if (m := re.match(r"diff --git a/(\S+) b/", sec))}


def file_patch_ids(diff_path: str) -> dict:
    """{path: patch-id of that file's own section} of a diff file; {} when unreadable (local.approve.keyed-by-content, #6589)."""
    out = {}
    for f, sec in diff_sections(diff_path).items():
        r = subprocess.run(["git", "patch-id", "--stable"], input=sec.encode(), capture_output=True)
        out[f] = (r.stdout.decode().split(" ")[0] if r.returncode == 0 and r.stdout else "") or hashlib.sha256(sec.encode()).hexdigest()
    return out


def same_refused_diffs(r: dict, s: dict) -> bool:
    """local.approve.keyed-by-content (#6589): every file the new refusal names has, in the new diff, the patch-id it had in the diff the
    manager approved; files the refusal does not name (other tests, a rebase's base) never matter. No named file: no match."""
    named, had = refused_files(r.get("findings", "")), s.get("approved_diff_files") or {}
    if not named or not had:
        return False
    now = file_patch_ids(r.get("evidence", ""))
    return all(f in had and now.get(f) == had[f] for f in named)


def refused_files(findings: str) -> list[str]:
    """The files a pinned-checks refusal names: `<path>: <reason>` lines and the weakened tests' `(a, b)` list."""
    named = re.findall(r"(?m)^([\w./-]+\.[\w]+): ", findings or "")
    for group in re.findall(r"weakens existing tests \(([^)]*)\)", findings or ""):
        named += [x.strip() for x in group.split(",") if x.strip()]
    return list(dict.fromkeys(named))


def named_files(said: str, ladder: str, ext: str) -> list[str]:
    """The files an approve names (2026-11-25, app-bugs nightly-green-1, alerts 1863/1869): the ladder's own red rows first, since an
    alert's one-line text is cut to 300 characters and named only ".html" or a path's tail ("chero-server/tests/..."). A name that is
    the tail of a longer name found is a cut-off copy of it and is dropped."""
    return whole_names(list(dict.fromkeys(re.findall(r"[\w/][\w./-]*" + ext + r"\b", ladder + "\n" + said))))


def whole_names(names) -> list[str]:
    """The names that are not the cut-off tail of another name in the list."""
    return [f for f in names if not any(o != f and o.endswith(f) for o in names)]
