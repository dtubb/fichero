#!/usr/bin/env python3
"""Every engine route has an app half a view reaches (#7820).

check_endpoint_coverage_matrix asks whether ANY Swift code names an operation; a service method
nothing calls passes it (the multilingual calls of #7819 sat uncalled that way). This guard asks the
stronger question: is the operation's generated name or path in a Swift function a view reaches?

Reach is a name graph. The seeds are every identifier and path literal in Views/ and App/; a
function whose name is in the reached set is reached, and what its body names joins the set, until
nothing changes. An operation is reached when its operation name or path is in the set, or when its
handler invokes an action the app names (the matrix guard's action reach).

An unreached operation must be one of:
  - internal: a ledger entry of class not-for-app in check_endpoint_coverage_matrix_known_gaps.json,
    or an INTERNAL pattern below, each with its reason;
  - already tracked: any other ledger entry in that file (app-todo, remove, merge);
  - in check_route_has_app_half_baseline.json, today's gaps. It only shrinks: an entry that is now
    reached, internal, tracked or gone fails.

ponytail: names are matched without types, so two functions called `load` share a reach; a type-aware
graph is the upgrade if that hides gaps.

Usage:
    scripts/check_route_has_app_half.py [--list]
    scripts/check_route_has_app_half.py --self-test
"""
from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

from _check_floor import require_scan_floor
from matrix_guardrail_common import (
    HTTP_METHODS,
    ROOT,
    dialled_paths,
    endpoint_key,
    expand_swift_path_components,
    load_openapi,
    normalize_path,
    normalize_source,
    source_identifiers,
    strip_swift_comments,
    swift_operation_name,
)

BASELINE_PATH = Path(__file__).with_name("check_route_has_app_half_baseline.json")
APP_ROOT = ROOT / "fichero" / "fichero"
VIEW_DIRS = ("Views", "App")

# Routes the app never calls by design and the matrix ledger does not list; pattern -> reason.
INTERNAL: dict[str, str] = {
    "GET /api/health*": "liveness probe for the process that starts the engine, not a view",
}

_FUNC_RE = re.compile(r"\bfunc\s+([A-Za-z_][A-Za-z0-9_]*)|\binit\s*[(?!]")
_TYPE_RE = re.compile(r"\b(?:class|struct|actor|enum|extension)\s+([A-Za-z_][A-Za-z0-9_]*)")


@dataclass(frozen=True)
class Func:
    name: str
    idents: frozenset[str]
    paths: frozenset[str]


@dataclass(frozen=True)
class Op:
    key: str
    name: str
    path: str


def _blob(text: str) -> str:
    return normalize_source(expand_swift_path_components(text))


def split_funcs(text: str) -> list[Func]:
    """The functions in comment-free Swift `text`, found by brace matching.

    An `init` is named after the type declared above it, so a view that builds `Model(...)` reaches what the init calls."""
    funcs: list[Func] = []
    pos = 0
    while True:
        match = _FUNC_RE.search(text, pos)
        if not match:
            break
        brace = text.find("{", match.end())
        if brace == -1:
            break
        depth, end = 0, brace
        for end in range(brace, len(text)):
            if text[end] == "{":
                depth += 1
            elif text[end] == "}":
                depth -= 1
                if depth == 0:
                    break
        body = _blob(text[match.start():end + 1])
        name = match.group(1)
        if name is None:
            types = _TYPE_RE.findall(text, 0, match.start())
            name = types[-1] if types else "init"
        funcs.append(Func(name, source_identifiers(body), dialled_paths(body)))
        pos = end + 1
    return funcs


def reached_ops(ops: list[Op], funcs: list[Func], view_text: str) -> set[str]:
    """Keys of the operations whose name or path a view reaches through the function name graph."""
    blob = _blob(view_text)
    names = set(source_identifiers(blob))
    paths = set(dialled_paths(blob))
    pending = list(funcs)
    changed = True
    while changed:
        changed = False
        for func in list(pending):
            if func.name in names:
                pending.remove(func)
                names |= func.idents
                paths |= func.paths
                changed = True
    return {op.key for op in ops if op.name in names or op.path in paths}


def internal(key: str) -> bool:
    return any(fnmatchcase(key, pattern) for pattern in INTERNAL)


def judge(
    ops: list[Op], reached: set[str], ledger: dict, baseline: set[str], by_action: set[str]
) -> tuple[list[str], list[str]]:
    """(new gaps, stale baseline entries)."""
    gaps = {
        op.key for op in ops
        if op.key not in reached and op.key not in by_action and not internal(op.key) and op.key not in ledger
    }
    return sorted(gaps - baseline), sorted(baseline - gaps)


def load_ops() -> list[Op]:
    _path, spec = load_openapi()
    ops = []
    for path, item in sorted(spec.get("paths", {}).items()):
        if not isinstance(item, dict):
            continue
        for method, operation in sorted(item.items()):
            if method.lower() in HTTP_METHODS and isinstance(operation, dict):
                ops.append(Op(
                    endpoint_key(method, path),
                    swift_operation_name(operation.get("operationId", "")),
                    normalize_path(path),
                ))
    return ops


def scan_swift() -> tuple[list[Func], str]:
    funcs: list[Func] = []
    view_text: list[str] = []
    for path in sorted(APP_ROOT.rglob("*.swift")):
        text = strip_swift_comments(path.read_text(encoding="utf-8", errors="ignore"))
        in_view = path.relative_to(APP_ROOT).parts[0] in VIEW_DIRS
        if in_view:
            view_text.append(text)
        else:
            found = split_funcs(text)
            funcs += found
    return funcs, "\n".join(view_text)


def _self_test() -> int:
    ops = [Op("GET /api/wired", "wiredApiWiredGet", "/wired"), Op("GET /api/planted", "plantedApiPlantedGet", "/planted")]
    service = 'func loadWired() { client.wiredApiWiredGet() }\nfunc loadPlanted() { client.plantedApiPlantedGet() }\n'
    funcs = split_funcs(service)
    ok = {f.name for f in funcs} == {"loadWired", "loadPlanted"}
    reached = reached_ops(ops, funcs, "Button { store.loadWired() }")
    ok &= reached == {"GET /api/wired"}
    new, stale = judge(ops, reached, {}, set(), set())
    ok &= new == ["GET /api/planted"] and stale == []
    new, stale = judge(ops, reached, {}, {"GET /api/planted", "GET /api/wired"}, set())
    ok &= new == [] and stale == ["GET /api/wired"]
    ok &= judge(ops, reached, {"GET /api/planted": {"class": "not-for-app"}}, set(), set()) == ([], [])
    print("self-test " + ("ok" if ok else "FAILED: reach, a planted route or the stale rule was judged wrongly"))
    return 0 if ok else 1


def main() -> int:
    if "--self-test" in sys.argv:
        return _self_test()
    import check_endpoint_coverage_matrix as matrix

    ops = load_ops()
    funcs, view_text = scan_swift()
    require_scan_floor(len(ops), 332, "OpenAPI operations")
    require_scan_floor(len(funcs), 1000, "Swift functions outside Views")
    reached = reached_ops(ops, funcs, view_text)
    baseline = set(json.loads(BASELINE_PATH.read_text(encoding="utf-8")))
    new, stale = judge(ops, reached, matrix.KNOWN_GAPS, baseline, matrix.action_reached_now())
    print(f"Route app-half guardrail: {len(ops)} operations, {len(reached)} reached by a view, baseline {len(baseline)}")
    if "--list" in sys.argv:
        print("\n".join(sorted({op.key for op in ops} - reached)))
    if new:
        print(f"\n  {len(new)} route(s) no view reaches (wire a view to call it, or mark it internal with a reason):")
        print("\n".join(f"      {key}" for key in new))
    if stale:
        print(f"\n  {len(stale)} baseline entr(y/ies) are now reached, internal, tracked or gone; remove them:")
        print("\n".join(f"      {key}" for key in stale))
    if new or stale:
        return 1
    print("\n✓ Every route has an app half or sits in the shrink-only baseline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
