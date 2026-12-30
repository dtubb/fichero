"""What the builder fixes or spells out itself when a guard is red for a mechanical reason (owner 2026-11-14: the builder
hand-holds the lanes, not the manager). Two parts:

- `allowlist_only_removed`: the `allowlist-entries-only-removed` rule class. A pinned guard's allowlist (a top-level literal assigned
  to a name like KNOWN_VIOLATIONS, or a known-gaps / allowlist JSON) that only LOST entries makes the guard stricter, never looser,
  so the ladder judges with head's copy of that one file instead of refusing a pinned-file change.
- `fix_hints`: the exact command for a red that is one, put in the alert or the fix brief: a stale allowlist entry ("drop from the
  set"), a missing `Spec-change:` trailer, stale generated contracts or embed list.
"""
from __future__ import annotations

import ast
import json
import os
import re
import shlex
import subprocess
import sys
from typing import Callable

ALLOWLIST_NAME = re.compile(r"KNOWN|ALLOW|EXEMPT", re.I)  # ponytail: by name; a REQUIRED_* list or a ratchet BASELINE never matches
# a JSON allowlist by its kind of file, never a name pattern (review: a release_size_baseline.json key removed reads as a first run, looser)
ALLOWLIST_JSON = re.compile(r"(_known_gaps|_allowlist|(^|/)check_\w+_baseline)\.json$")  # a guard's baseline (check_<x>_baseline.json) too:
# fewer entries accepted is stricter (2026-11-27, seg-finish #7077: its shrunk check_spec_app_evidence_baseline.json was thrown away)


def _literal_items(node) -> list[tuple[str, str]] | None:
    """(key dump, value dump) per entry of a dict/set/list/tuple literal; None for anything else (a call, a comprehension)."""
    if isinstance(node, ast.Dict) and None not in node.keys:
        return [(ast.dump(k), ast.dump(v)) for k, v in zip(node.keys, node.values, strict=True) if k is not None]
    if isinstance(node, (ast.Set, ast.List, ast.Tuple)):
        return [(ast.dump(e), "") for e in node.elts]
    return None


def _assign(stmt) -> tuple[str, object, object] | None:
    if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
        return stmt.targets[0].id, None, stmt.value
    if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
        return stmt.target.id, ast.dump(stmt.annotation), stmt.value
    return None


def _py_only_removed(before: str, after: str) -> bool:
    try:
        a, b = ast.parse(before), ast.parse(after)
    except SyntaxError:
        return False
    if len(a.body) != len(b.body) or ast.dump(a) == ast.dump(b):
        return False
    for x, y in zip(a.body, b.body, strict=True):
        if ast.dump(x) == ast.dump(y):
            continue
        ax, ay = _assign(x), _assign(y)
        if not ax or not ay or ax[:2] != ay[:2] or not ALLOWLIST_NAME.search(ax[0]) or type(ax[2]) is not type(ay[2]):
            return False
        old, new = _literal_items(ax[2]), _literal_items(ay[2])
        if old is None or new is None or len(new) > len(old) or len({k for k, _ in new}) != len(new):  # a repeated key: the later one wins, whatever the first says
            return False
        cut = _cut_counts(ax[2], ay[2])  # #7166: a ratchet count cut to a smaller int is stricter too
        if any(e not in old and e not in cut for e in new) or (len(new) == len(old) and not cut):
            return False
    return True


def _cut_counts(old, new) -> set[tuple[str, str]]:
    """(key dump, value dump) of the new dict literal's entries that kept their key and went from one int to a smaller non-negative int."""
    if not (isinstance(old, ast.Dict) and isinstance(new, ast.Dict)) or None in old.keys or None in new.keys:
        return set()
    was = {ast.dump(k): v.value for k, v in zip(old.keys, old.values, strict=True) if isinstance(v, ast.Constant) and type(v.value) is int}
    return {(ast.dump(k), ast.dump(v)) for k, v in zip(new.keys, new.values, strict=True)
            if isinstance(v, ast.Constant) and type(v.value) is int and 0 <= v.value < was.get(ast.dump(k), -1)}


def _json_subset(new, old) -> bool:
    """Every entry of `new` is in `old` exactly (review: a reworded value at any depth was let through); nested containers too."""
    if isinstance(new, dict) and isinstance(old, dict):
        return set(new) <= set(old) and all(_json_subset(new[k], old[k]) for k in new)
    if isinstance(new, list) and isinstance(old, list):
        return all(e in old for e in new)
    return new == old


def allowlist_only_removed(path: str, before: str, after: str) -> bool:
    """`allowlist-entries-only-removed`: the file's only change is entries removed from an allowlist (a Python guard: top-level
    literals assigned to a KNOWN/ALLOW/EXEMPT name; a `*_known_gaps.json` or `*_allowlist.json`), none added, every other statement
    and every kept entry identical; in a Python dict literal an entry may instead keep its key and have its int count cut (#7166). Comments are free (the AST ignores them). `before` is the PINNED copy, never the lane's merge base."""
    if path.endswith(".py"):
        return _py_only_removed(before, after)
    if path.endswith(".json") and ALLOWLIST_JSON.search(path):
        try:
            old, new = json.loads(before), json.loads(after)
        except ValueError:
            return False
        return old != new and _json_subset(new, old)
    return False


BASELINE_NAME = re.compile(r"BASELINE", re.I)


def _lowered(old, new) -> int | None:
    """How many ints went down between two parsed JSON values of the same shape (same keys, same list lengths, every non-int equal);
    None when anything else differs or any int went up (bools are not ints here)."""
    isint = lambda v: isinstance(v, int) and not isinstance(v, bool)  # noqa: E731
    if isint(old) and isint(new):
        return None if new > old or new < 0 else int(new < old)
    if isinstance(old, dict) and isinstance(new, dict) and old.keys() == new.keys():
        parts = [_lowered(old[k], new[k]) for k in old]
    elif isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        parts = [_lowered(a, b) for a, b in zip(old, new, strict=True)]
    else:
        return 0 if type(old) is type(new) and old == new else None
    return None if None in parts else sum(parts)


def _py_baseline_lowered(before: str, after: str) -> bool:
    try:
        a, b = ast.parse(before), ast.parse(after)
    except SyntaxError:
        return False
    if len(a.body) != len(b.body):
        return False
    lowered = 0
    for x, y in zip(a.body, b.body, strict=True):
        if ast.dump(x) == ast.dump(y):
            continue
        ax, ay = _assign(x), _assign(y)
        if not ax or not ay or ax[:2] != ay[:2] or not BASELINE_NAME.search(ax[0]) or not (isinstance(ax[2], ast.Dict) and isinstance(ay[2], ast.Dict)):
            return False
        try:
            n = _lowered(ast.literal_eval(ax[2]), ast.literal_eval(ay[2]))
        except (ValueError, TypeError, SyntaxError, RecursionError):
            return False
        if not n:
            return False
        lowered += n
    return lowered > 0


def baseline_only_lowered(path: str, before: str, after: str) -> bool:
    """#8030: the file's only change is one or more integer values of a baseline mapping going DOWN (a ratchet count cut: stricter). A `*_baseline.json`:
    same keys and values everywhere but ints that went down. A .py: the only changed top-level statements are assignments to a BASELINE-named
    dict literal changed the same way. A raised value, an added/removed/renamed key or any other edit is not this. `before` is the PINNED copy."""
    if path.endswith("_baseline.json"):  # by kind of file, as ALLOWLIST_JSON: another .json (a perf corpus's args) is a workload, not a ratchet
        try:
            return bool(_lowered(json.loads(before), json.loads(after)))
        except ValueError:
            return False
    return path.endswith(".py") and _py_baseline_lowered(before, after)


def within(new, refs) -> bool:
    """Every entry of `new` is in one of `refs` (parsed JSON, same shape), and an int is at most the largest there: a regenerated
    guard-data file that grew past both sides of a merge is not accepted."""
    if isinstance(new, bool) or not isinstance(new, (dict, list, int)):
        return any(new == r for r in refs)
    if isinstance(new, int):
        return any(isinstance(r, int) and not isinstance(r, bool) for r in refs) and new <= max(r for r in refs if isinstance(r, int) and not isinstance(r, bool))
    if isinstance(new, list):
        return all(any(isinstance(r, list) and e in r for r in refs) for e in new)
    return all(within(v, [r[k] for r in refs if isinstance(r, dict) and k in r]) and any(isinstance(r, dict) and k in r for r in refs) for k, v in new.items())


GUARD_DATA_REGEN = {  # #9176 (#6891, first slice): guard data rewritten by its own guard on the merged candidate, never merged by hand. ponytail: a table; upgrade: [check] names it
    "scripts/check_python_file_size_ratchet_baseline.json": ("scripts/check_python_file_size_ratchet.py", "--generate"),
}


REGEN_TIMEOUT_S = 300


def guard_data_rebake(repo, wt: str, files: list[str]) -> Callable | None:
    """The `rebake` of guard data (`train._rebaked` runs it over the merge): each file's own guard run in the merged tree, its output kept only
    when it holds nothing neither side had (`within`: no added entry, no raised count). None when a file has no guard in GUARD_DATA_REGEN;
    the rebake gives None, with `.why`, when a guard fails or hangs."""
    from fichero_builder import land_tool
    if not set(files) <= set(GUARD_DATA_REGEN):
        return None
    sides = {f: [t for r in (":2", ":3") if (t := subprocess.run([land_tool.GIT, "-C", wt, "show", f"{r}:{f}"], capture_output=True, text=True).stdout)] for f in files}  # ours, theirs

    def rebake(merged: str) -> dict | None:
        out = {}
        for f in files:
            script, flag = GUARD_DATA_REGEN[f]
            r = subprocess.run([sys.executable, script, flag], cwd=wt, capture_output=True, text=True, timeout=REGEN_TIMEOUT_S,
                               env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
            try:
                ok = r.returncode == 0 and within(json.loads(r.stdout), [json.loads(t) for t in sides[f]])
            except ValueError:
                ok = False
            if not ok:
                rebake.why = f"{script} {flag} {'failed' if r.returncode else 'wrote more than either side held'}"
                return None
            out[f] = r.stdout if r.stdout.endswith("\n") else r.stdout + "\n"
        return out
    rebake.why = ""
    return rebake


STALE_HEAD = re.compile(r"(drop from the set|now clean; remove them|remove from)\b[^\n]*:\s*$", re.I)


def stale_keys(output: str, whole: bool = False) -> list[str]:
    """The entries a guard calls stale: the indented lines under its 'drop from the set:' (or 'now clean; remove them:') line."""
    keys, on, indent = [], False, None
    for ln in output.splitlines():
        if STALE_HEAD.search(ln):
            on, indent = True, None
            continue
        if on:
            if not ln.strip() or not ln[:1].isspace() or ln.strip().startswith(("✗", "Fix")):
                on = False
                continue
            width = len(ln) - len(ln.lstrip())
            if whole and indent is None:
                indent = width
            if whole and width < indent:  # the guard's next, less indented line ("operations no spec names: ...") is not a key
                on = False
                continue
            keys.append((ln.strip() if whole else ln.split()[0]).strip("'\""))  # whole: a key with spaces ("GET /a")
    return keys


def entry_lines(text: str, keys: list[str]) -> dict[str, tuple[int, int]]:
    """{key: (first line, last line)} of each key's entry in the file's top-level allowlist literals (a dict entry runs to its value's end)."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {}
    out: dict[str, tuple[int, int]] = {}
    lines = text.splitlines()

    def end(n: int) -> int:  # a parenthesised value's closing `),` is not in the AST: take the lines that are only that
        while n < len(lines) and lines[n].strip() and not lines[n].strip().strip("),"):
            n += 1
        return n
    for stmt in tree.body:
        a = _assign(stmt)
        if not a or not ALLOWLIST_NAME.search(a[0]):
            continue
        node = a[2]
        pairs = list(zip(node.keys, node.values, strict=True)) if isinstance(node, ast.Dict) else [(e, e) for e in getattr(node, "elts", [])]
        for k, v in pairs:
            last = end(v.end_lineno or k.lineno)
            if (isinstance(k, ast.Constant) and k.value in keys and node.lineno < k.lineno and last < (node.end_lineno or 0)
                    and lines[k.lineno - 1].lstrip().startswith(("'", '"'))):  # the entry has its own lines: deleting them leaves valid code
                out[k.value] = (k.lineno, last)
    return out


SPEC_TRAILER_HINT = ("git commit --amend --no-edit --trailer \"Spec-change: <what changed and why>, ruled by the manager\"  "
                     "# the trailer must name the owner's or the manager's ruling (check_spec_acceptance)")
REGEN_RED = re.compile(r"stale|regenerat|out of date|not current|does not match", re.I)


def sections(text: str) -> list[tuple[str, str]]:
    """(guard script path, its output) per `FAIL: scripts/check_x.py` block, the ready script's and the ladder's shape."""
    parts = re.split(r"(?m)^FAIL: (\S+\.py)\s*$", text or "")
    return [(parts[i], parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def fix_hints(text: str, read, regen: tuple = (), contract_guards: tuple = (), issue: str = "") -> list[str]:
    """The exact command per mechanical red in `text` (blocks of `FAIL: <guard path>` and what it printed). `read(path)` is head's copy
    of a file ('' when absent). One line each; nothing for a red that needs a person."""
    hints = []
    for script, out in sections(text):
        if keys := stale_keys(out):
            spans = entry_lines(read(script), keys)
            if spans and len(spans) == len(keys):
                cmd = " ".join(f"-e '{a}d'" if a == b else f"-e '{a},{b}d'" for a, b in sorted(spans.values()))
                hints.append(f"{script}: stale allowlist entries {', '.join(keys)}: sed -i '' {cmd} {shlex.quote(script)}"
                             " (ruled allowlist-entries-only-removed: the ladder judges with that copy)")
            else:
                hints.append(f"{script}: stale allowlist entries {', '.join(keys)}: remove them from its allowlist (not found as one literal entry each)")
        if "Spec-change:" in out and "check_spec_acceptance" in script:
            hints.append(f"{script}: {SPEC_TRAILER_HINT}")
        if regen and (script in contract_guards or (REGEN_RED.search(out) and re.search(r"contract|openapi|embed|generated", script))):
            msg = f"chore(contract): regenerate the contracts and the engine embed list after the rebase ({issue or 'generated files'})"
            hints.append(f"{script}: regenerate and commit: {' && '.join(regen)} && git add -u && git commit -m {shlex.quote(msg)} -m 'Written-By: <your model>'")
    return list(dict.fromkeys(hints))


CLASSES = ("known-gaps-now-clean", "ratchet-baseline-lower", "openapi-regen", "spec-change-trailer", "requirements-regen",
           "app-evidence-baseline-lower")  # [check].autofix names these and nothing else
EVIDENCE_GUARD = "check_spec_app_evidence.py"
EVIDENCE_BASELINE = "scripts/check_spec_app_evidence_baseline.json"
KNOWN_GAPS_GUARD = "check_endpoint_coverage_matrix.py"
REQUIREMENTS_GUARD = "check_requirements_matches_pyproject.py"
REQUIREMENTS_RED = re.compile(r"MISSING from requirements\.txt|but NOT in pyproject|specifier mismatch")  # the plain guard's own lines
REQUIREMENTS_FILE = "fichero-server/requirements.txt"
RATCHET_RED = re.compile(r"down to (\d+) \(baseline (\d+)\)[^\n]*--update-baseline")
RATCHET_FILE = re.compile(r"\.json$")  # ponytail: a ratchet's baseline is a JSON file; upgrade: the guard names its file
DROP_KEYS = ("import json,sys; p=sys.argv[1]; d=json.load(open(p)); [d.pop(k) for k in sys.argv[2:]]; "
             "open(p,'w').write(json.dumps(d,indent=2,ensure_ascii=False)+chr(10))")  # the file's own shape: 2-space indent, one entry a line


def plan(classes, text: str, brief: str, read, regen: tuple = (), contract_guards: tuple = ()) -> list[dict]:
    """The fixes the opted-in `classes` make for the reds in `text` (blocks of `FAIL: <guard path>` and what it printed), each decided by
    that output alone: {class, rung (the guard), cmds (shell lines run in the worktree; `{python}` is the rules' interpreter),
    allowed (files the class may change; None = the commit amends), amend (the trailer line)}. `ask` entries are a red the manager
    answers: the spec-change class with no `Spec-change:` line in the brief (a script cannot make up a ruling)."""
    out = []
    for script, said in sections(text):
        if "known-gaps-now-clean" in classes and script.endswith(KNOWN_GAPS_GUARD) and (keys := stale_keys(said, whole=True)):
            data = script[:-3] + "_known_gaps.json"
            out.append({"class": "known-gaps-now-clean", "rung": script, "cmds": ["{python} -c " + shlex.quote(DROP_KEYS) + " " + shlex.quote(data) + " " + " ".join(shlex.quote(k) for k in keys)],
                        "allowed": (data,)})
        if "ratchet-baseline-lower" in classes and (m := RATCHET_RED.search(said)) and int(m[1]) < int(m[2]):
            out.append({"class": "ratchet-baseline-lower", "rung": script, "cmds": ["{python} " + shlex.quote(script) + " --update-baseline"], "allowed": RATCHET_FILE})
        if "app-evidence-baseline-lower" in classes and script.endswith(EVIDENCE_GUARD) and "now pass; remove them" in said:  # its own --update-baseline refuses to grow
            out.append({"class": "app-evidence-baseline-lower", "rung": script, "cmds": ["{python} " + shlex.quote(script) + " --update-baseline"], "allowed": (EVIDENCE_BASELINE,)})
        if "requirements-regen" in classes and script.endswith(REQUIREMENTS_GUARD) and REQUIREMENTS_RED.search(said):
            out.append({"class": "requirements-regen", "rung": script, "cmds": ["{python} " + shlex.quote(script) + " --fix"], "allowed": (REQUIREMENTS_FILE,)})
        if "openapi-regen" in classes and regen and (script in contract_guards or (REGEN_RED.search(said) and re.search(r"contract|openapi|embed|generated", script))):
            out.append({"class": "openapi-regen", "rung": script, "cmds": list(regen), "allowed": None})
        if "spec-change-trailer" in classes and "Spec-change:" in said and "check_spec_acceptance" in script:
            line = next((ln.strip() for ln in (brief or "").splitlines() if ln.strip().startswith("Spec-change:")), "")
            out.append({"class": "spec-change-trailer", "rung": script, "cmds": [], "amend": line, "ask": not line})
    return out


def trailers_in_order(msg: str) -> bool:
    """local.flow.trailer-order-fixed (#7313): `Written-By:` is the last line, and a `Spec-change:` line is directly above it."""
    lines = msg.rstrip("\n").split("\n")
    sc = [i for i, x in enumerate(lines) if x.startswith("Spec-change: ")]
    wb = [i for i, x in enumerate(lines) if x.startswith("Written-By: ")]
    return len(wb) == 1 and wb[0] == len(lines) - 1 and all(i == wb[0] - 1 for i in sc) and len(sc) <= 1


def with_trailers_in_order(msg: str) -> str:
    """`msg` with only its `Spec-change:` and `Written-By:` lines moved: the body keeps every other line as it was."""
    lines = msg.rstrip("\n").split("\n")
    trail = [x for x in lines if x.startswith("Spec-change: ")] + [x for x in lines if x.startswith("Written-By: ")]
    body = [x for x in lines if not x.startswith(("Spec-change: ", "Written-By: "))]
    while body and not body[-1].strip():
        body.pop()
    return "\n".join(body + [""] + trail) + "\n"


def fix_trailer_order(worktree, base: str, head: str = "HEAD") -> str:
    """Rewrite the commits of base..head whose trailers are out of order, moving only trailer lines: every tree, author and date stays,
    so the tree hash of every commit is unchanged. A merge in the range is left alone. Returns the new head, or "" when nothing was
    wrong or nothing could be done; one `trailer-order` journal row names the commits when it rewrote. ponytail: the commits are rebuilt
    with `commit-tree`, not a rebase, since only messages change."""
    import subprocess
    from fichero_builder import journal

    def git(*a, env=None, inp=None):
        return subprocess.run(["git", "-c", "safe.directory=*", "-C", str(worktree), *a], capture_output=True, text=True, input=inp, env=env)
    if git("rev-list", "--merges", f"{base}..{head}").stdout.strip():
        return ""
    shas = git("rev-list", "--reverse", f"{base}..{head}").stdout.split()
    msgs = {s: git("log", "-1", "--format=%B", s).stdout for s in shas}
    if all(trailers_in_order(m) for m in msgs.values()) or not shas:
        return ""
    import os
    parent, moved = base, []
    for s in shas:
        fmt = git("log", "-1", "--format=%an%n%ae%n%aI%n%cn%n%ce%n%cI", s).stdout.split("\n")
        env = {**os.environ, "GIT_AUTHOR_NAME": fmt[0], "GIT_AUTHOR_EMAIL": fmt[1], "GIT_AUTHOR_DATE": fmt[2],
               "GIT_COMMITTER_NAME": fmt[3], "GIT_COMMITTER_EMAIL": fmt[4], "GIT_COMMITTER_DATE": fmt[5]}
        text = msgs[s] if trailers_in_order(msgs[s]) else with_trailers_in_order(msgs[s])
        if text != msgs[s]:
            moved.append(s[:12])
        r = git("commit-tree", f"{s}^{{tree}}", "-p", parent, env=env, inp=text)
        if r.returncode:
            return ""
        parent = r.stdout.strip()
    if head == "HEAD" and git("symbolic-ref", "-q", "HEAD").returncode == 0 and git("reset", "--soft", parent).returncode:
        return ""
    journal.append("trailer-order", worktree=str(worktree), commits=moved, head=parent, detail="Spec-change and Written-By moved to the end of the message; trees unchanged")
    return parent
