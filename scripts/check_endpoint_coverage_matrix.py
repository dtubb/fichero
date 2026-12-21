#!/usr/bin/env python3
"""Completeness-matrix guardrail for endpoint wiring (#1925, #4212).

Every OpenAPI operation is reached by the app, or has an entry in
check_endpoint_coverage_matrix_known_gaps.json that says why not: a class (app-todo,
not-for-app, remove, merge), an area, a why, and the fields its class needs.

An operation is reached when its generated operation name, or its path in code that is not a
comment, is in the app's Swift code, or when its handler invokes a registered action whose name
the Swift code holds (the generated AppleScript verb tables do not count). The CLI figures are
printed and decide no gap: the generated CLI surface is built from the same schema, so only the
hand-written figure measures CLI adoption.

Fails on: an unreached operation with no entry; an entry with no class, an unknown class or a
missing field; an app-todo whose spec is not a file, or a "no spec" count other than
_meta.no_spec_max (it may only fall); an issue that is not a number or "to-file"; a stale entry
(the operation is reached now, or gone); an app_reach claim no Swift code confirms; a route no
spec names beyond the baseline (#7067).

Usage:
    scripts/check_endpoint_coverage_matrix.py [--class CLASS] [--area AREA]
    scripts/check_endpoint_coverage_matrix.py --todo [--class CLASS] [--area AREA]
    scripts/check_endpoint_coverage_matrix.py --list
    scripts/check_endpoint_coverage_matrix.py --help
"""
from __future__ import annotations

import ast
import re
import sys

from _check_floor import require_scan_floor
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path

import json

from matrix_guardrail_common import (
    ROOT,
    HTTP_METHODS,
    endpoint_key,
    load_known_gaps,
    load_openapi,
    dialled_paths,
    normalize_path,
    read_normalized_blob,
    read_swift_code_blob,
    strip_swift_comments,
    source_identifiers,
    swift_operation_name,
)
from _scan_files import scan_rglob

# The whole app target. This check asks whether an endpoint is REACHED, not where the call
# lives — the "wiring belongs in a store" rule is a different guardrail's business, which the
# old scope already had to concede for PairingTypes.swift (2026-08-28). It scanned only
# `Services/*Service*.swift` and `Models/*Store*.swift`, and once comments stopped standing in
# for calls that scope reported `GET /api/health` as unreached while three files call
# `healthCheckApiHealthGet` — from App/AppState and RemoteClientPairing (2026-09-27).
SWIFT_SOURCES = sorted(
    [
        *scan_rglob((ROOT / "fichero" / "fichero"), "*.swift"),
        *scan_rglob((ROOT / "fichero" / "fichero-core" / "Sources"), "*.swift"),
    ]
)
CLI_SOURCES = sorted(scan_rglob((ROOT / "fichero-cli" / "src" / "fichero_cli"), "*.py"))
KNOWN_GAPS = load_known_gaps(
    Path(__file__).with_name("check_endpoint_coverage_matrix_known_gaps.json")
)
_META = KNOWN_GAPS.pop("_meta")
# app-todo entries whose spec is the words "no spec"; may only fall.
NO_SPEC_MAX = _META["no_spec_max"]

# The four reasons an operation the app does not call may stay uncalled, and what each must say.
# An `issue` is a number, or "to-file" while its umbrella issue is not filed yet.
CLASS_FIELDS = {
    "app-todo": ("spec", "surface"),
    "not-for-app": ("user",),
    "remove": ("replaced_by", "issue"),
    "merge": ("target", "issue"),
}
ISSUE_PENDING = "to-file"
COMMON_FIELDS = ("area", "why")


def ledger_failures(ledger: dict, root: Path, no_spec_max: int) -> list[str]:
    """What is wrong with the ledger's entries themselves, one line each."""
    classes = ", ".join(sorted(CLASS_FIELDS))
    failures: list[str] = []
    for endpoint, entry in sorted(ledger.items()):
        if not isinstance(entry, dict):
            failures.append(f"{endpoint}: the entry is not an object with a class")
            continue
        cls = entry.get("class")
        if not cls:
            failures.append(f"{endpoint}: no class (one of {classes})")
            continue
        if cls not in CLASS_FIELDS:
            failures.append(f"{endpoint}: unknown class {cls!r} (one of {classes})")
            continue
        failures += [
            f"{endpoint}: {cls} entry has no {field}"
            for field in COMMON_FIELDS + CLASS_FIELDS[cls]
            if not entry.get(field)
        ]
        reach = entry.get("app_reach")
        if reach is not None and reach != "webview" and not str(reach).startswith("action:"):
            failures.append(f"{endpoint}: app_reach {reach!r} is neither action:<name> nor webview")
        issue = entry.get("issue")
        if issue and issue != ISSUE_PENDING and not (type(issue) is int and issue > 0):
            failures.append(f"{endpoint}: issue {issue!r} is neither an issue number nor {ISSUE_PENDING!r}")
        spec = entry.get("spec")
        if cls == "app-todo" and spec and spec != "no spec" and not (root / spec).is_file():
            failures.append(f"{endpoint}: app-todo spec {spec} is not a file")
    no_spec = sum(
        1 for entry in ledger.values()
        if isinstance(entry, dict) and entry.get("class") == "app-todo" and entry.get("spec") == "no spec"
    )
    if no_spec > no_spec_max:
        failures.append(f"{no_spec} app-todo entries say 'no spec'; _meta.no_spec_max allows {no_spec_max} (name a spec)")
    elif no_spec < no_spec_max:
        failures.append(
            f"{no_spec} app-todo entries say 'no spec'; lower _meta.no_spec_max from {no_spec_max} to {no_spec} (it may only fall)"
        )
    return failures


def select(ledger: dict, cls: str | None = None, area: str | None = None) -> dict:
    """The entries of class `cls` in area `area`; None matches any."""
    return {
        endpoint: entry for endpoint, entry in ledger.items()
        if (cls is None or entry.get("class") == cls) and (area is None or entry.get("area") == area)
    }


def class_table(ledger: dict) -> list[str]:
    """Counts per class, then one row per area with a column per class."""
    classes = sorted(CLASS_FIELDS)
    areas = sorted({entry["area"] for entry in ledger.values()})
    count = {(e["area"], e["class"]): 0 for e in ledger.values()}
    for entry in ledger.values():
        count[entry["area"], entry["class"]] += 1
    lines = ["  " + ", ".join(f"{cls}: {sum(1 for e in ledger.values() if e['class'] == cls)}" for cls in classes)]
    width = max([len("area"), *map(len, areas)])
    lines.append("  " + "area".ljust(width) + "".join(f"  {cls:>11}" for cls in classes))
    lines += ["  " + area.ljust(width) + "".join(f"  {count.get((area, cls), 0):>11}" for cls in classes) for area in areas]
    return lines


def todo_lines(ledger: dict) -> list[str]:
    """The app-todo entries grouped by surface, each with its spec."""
    by_surface: dict[str, list[str]] = {}
    for endpoint, entry in sorted(ledger.items()):
        if entry.get("class") == "app-todo":
            by_surface.setdefault(entry["surface"], []).append(f"    {endpoint}  ({entry['spec']})")
    lines: list[str] = []
    for surface in sorted(by_surface):
        lines += [f"  {surface}", *by_surface[surface]]
    return lines


def _option(args: list[str], name: str) -> str | None:
    """The value after `name` in `args`, or None when `name` is absent."""
    if name not in args:
        return None
    index = args.index(name) + 1
    if index >= len(args):
        raise SystemExit(f"{name} needs a value")
    return args[index]


# #7067: every route is named in a spec. Operations no spec named when this rule landed; it may only shrink.
SPEC_UNNAMED_BASELINE = set(
    json.loads(Path(__file__).with_name("check_endpoint_coverage_matrix_no_spec_baseline.json").read_text(encoding="utf-8"))
)


ROUTES_DIR = ROOT / "fichero-server" / "src" / "fichero_server" / "api" / "routes"
# The AppleScript verb tables name every registered action; they are generated, not the app choosing to call one.
VERB_TABLE_HEADER = "// Generated by scripts/check_sdef_current.py"
_ACTION_LITERAL_RE = re.compile(r'"([a-z][a-z0-9_]*(?:\.[a-z0-9_]+)+)"')


def swift_action_names(paths: list[Path]) -> set[str]:
    """Action-shaped string literals in Swift code: comments and the generated verb tables do not count."""
    names: set[str] = set()
    for path in paths:
        text = path.read_text(encoding="utf-8", errors="ignore")
        if not text.startswith(VERB_TABLE_HEADER):
            names.update(_ACTION_LITERAL_RE.findall(strip_swift_comments(text)))
    return names


def _is_registry_invoke(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and node.attr == "invoke"
        and isinstance(node.value, ast.Name)
        and node.value.id == "registry"
    )


def _invoked_action(call: ast.Call) -> str | None:
    """The action literal of `registry.invoke(db, "<a>", ...)` or `asyncio.to_thread(registry.invoke, db, "<a>", ...)`."""
    if _is_registry_invoke(call.func):
        args = call.args
    elif call.args and _is_registry_invoke(call.args[0]):
        args = call.args[1:]
    else:
        return None
    if len(args) >= 2 and isinstance(args[1], ast.Constant) and isinstance(args[1].value, str):
        return args[1].value
    return None


def handler_actions(paths: list[Path]) -> dict[str, set[str]]:
    """Function name -> the actions its body invokes as `registry.invoke(db, "<name>", ...)`."""
    found: dict[str, set[str]] = {}
    for path in paths:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            names = {name for call in ast.walk(node) if isinstance(call, ast.Call) if (name := _invoked_action(call))}
            if names:
                found.setdefault(node.name, set()).update(names)
    return found


def action_reached(openapi: dict, handlers: dict[str, set[str]], in_app: set[str]) -> set[str]:
    """Operations whose handler invokes an action the app names.

    The handler is found by FastAPI's default operation id, `<function><path with non-word chars as _>_<method>`;
    an operation with a custom id is not matched, so it can only read as unreached, never as reached.
    """
    reached: set[str] = set()
    for path, path_item in openapi.get("paths", {}).items():
        for method, operation in path_item.items():
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            suffix = re.sub(r"\W", "_", path) + "_" + method.lower()
            operation_id = operation.get("operationId", "")
            if operation_id.endswith(suffix) and handlers.get(operation_id[: -len(suffix)], set()) & in_app:
                reached.add(endpoint_key(method, path))
    return reached


def actions_in_app() -> set[str]:
    """Registered actions whose name the app's Swift code holds."""
    from check_app_intent_action_coverage import registered_actions

    return registered_actions() & swift_action_names(SWIFT_SOURCES)


def action_reached_now() -> set[str]:
    _openapi_path, openapi = load_openapi()
    return action_reached(openapi, handler_actions(sorted(scan_rglob(ROUTES_DIR, "*.py"))), actions_in_app())


def app_reach_failures(ledger: dict, in_app: set[str]) -> list[str]:
    """An `app_reach: action:<a>|<b>` claim holds when each name (a `*` glob allowed) matches an action the app names."""
    failures: list[str] = []
    for endpoint, entry in sorted(ledger.items()):
        reach = entry.get("app_reach", "") if isinstance(entry, dict) else ""
        if not reach.startswith("action:"):
            continue
        for name in reach.removeprefix("action:").split("|"):
            if not any(fnmatchcase(action, name) for action in in_app):
                failures.append(f"{endpoint}: app_reach names {name}, which no Swift code invokes")
    return failures


def spec_unnamed_failures(unnamed: list[str], baseline: set[str]) -> list[str]:
    """Operations no spec names that are not in the baseline: a new route needs a spec line."""
    return sorted(set(unnamed) - baseline)


# SWIFT_OPERATION_WITNESSES is gone. It listed ten endpoints reached through the generated
# client, whose path string therefore never appeared in Swift, and each had been added by hand
# as the gap was noticed. Matching the generated operation name for EVERY operation covers all
# ten, and 151 more the table had never caught up with (measured 2026-09-27).

# The generated CLI surface is derived from the same schema, so it is not evidence of CLI
# adoption; it is only evidence the generator is current. Hand-written CLI files are.
GENERATED_CLI_SURFACE = ROOT / "fichero-cli" / "src" / "fichero_cli" / "openapi_surface_generated.py"
HANDWRITTEN_CLI_SOURCES = [path for path in CLI_SOURCES if path != GENERATED_CLI_SURFACE]


@dataclass(frozen=True)
class Row:
    endpoint: str
    store: bool
    cli: bool
    handwritten_cli: bool

    @property
    def gap(self) -> bool:
        # Store only. `cli` is satisfied by a generated file for 738 of 742 operations, so
        # folding it in would mean a gap definition one of whose halves cannot fail.
        return not self.store


def scan() -> list[Row]:
    openapi_path, spec = load_openapi()
    del openapi_path
    # Tokenised once, not searched 742 times: the per-endpoint regex scans over a 10 MB blob
    # made this the guardrail suite's slowest script by minutes (2026-09-27).
    swift_blob = read_swift_code_blob(SWIFT_SOURCES)
    swift_names = source_identifiers(swift_blob)
    swift_paths = dialled_paths(swift_blob)
    cli_paths = dialled_paths(read_normalized_blob(CLI_SOURCES))
    handwritten_cli_paths = dialled_paths(read_normalized_blob(HANDWRITTEN_CLI_SOURCES))
    rows: list[Row] = []
    for path, path_item in sorted(spec.get("paths", {}).items()):
        if not isinstance(path_item, dict):
            continue
        for method, operation in sorted(path_item.items()):
            if method.lower() not in HTTP_METHODS or not isinstance(operation, dict):
                continue
            endpoint = endpoint_key(method, path)
            normalized = normalize_path(path)
            operation_name = swift_operation_name(operation.get("operationId", ""))
            rows.append(
                Row(
                    endpoint=endpoint,
                    # The generated client first, a hand-dialled path second. Both are whole-token
                    # lookups, so `listClaims` cannot answer for `listClaimsFor` and `/links`
                    # cannot answer for `/links/types`.
                    store=operation_name in swift_names or normalized in swift_paths,
                    cli=normalized in cli_paths,
                    handwritten_cli=normalized in handwritten_cli_paths,
                )
            )
    return rows


def _print_matrix(rows: list[Row]) -> None:
    for row in rows:
        status = "known" if row.endpoint in KNOWN_GAPS else "NEW" if row.gap else "ok"
        print(
            f"  [{status}] {row.endpoint} | store={'Y' if row.store else 'N'} | "
            f"cli={'Y' if row.cli else 'N'}"
        )


def main() -> int:
    if any(arg in ("-h", "--help") for arg in sys.argv[1:]):
        print(__doc__)
        return 0

    args = sys.argv[1:]
    shown = select(KNOWN_GAPS, _option(args, "--class"), _option(args, "--area"))
    if "--todo" in args:
        print(f"App-todo endpoints by surface ({sum(e['class'] == 'app-todo' for e in shown.values())}):\n")
        print("\n".join(todo_lines(shown)))
        return 0

    rows = scan()
    known = set(KNOWN_GAPS)

    if "--list" in sys.argv[1:]:
        print(f"Endpoint coverage matrix ({len(rows)} operations):\n")
        _print_matrix(rows)
        return 0

    store_missing = sum(not row.store for row in rows)
    cli_missing = sum(not row.cli for row in rows)
    handwritten_cli = sum(row.handwritten_cli for row in rows)

    print("Endpoint coverage matrix guardrail:")
    print(f"  scanned {len(rows)} operation(s)")
    # #4487 scan floor: on the SCANNED population. 664 ops on 2026-08-02.
    require_scan_floor(len(rows), 332, "OpenAPI operations (664 on 2026-08-02)")
    by_action = action_reached_now()
    found = {row.endpoint: row for row in rows if row.gap and row.endpoint not in by_action}
    new = sorted(set(found) - known)
    stale = sorted(known - set(found))
    print(f"  reached only through an action the app invokes: {sum(row.gap for row in rows) - len(found)}")
    print(f"  store missing: {store_missing}")
    print(f"  absent from the GENERATED cli surface: {cli_missing} "
          "(a generator-freshness signal, not CLI adoption — see the module docstring)")
    print(f"  reached from HAND-WRITTEN cli code: {handwritten_cli} of {len(rows)}")
    print(f"  current gaps: {len(found)}; known baseline: {len(known)}")
    print(f"\n  why the app does not call them ({len(shown)} shown):")
    print("\n".join(class_table(shown)))

    if stale:
        print(f"\n  {len(stale)} KNOWN_GAPS entries are now clean; remove them:")
        for endpoint in stale:
            print(f"      {endpoint}")

    import report_engine_ux_coverage

    _openapi_path, openapi = load_openapi()
    unnamed = report_engine_ux_coverage.unnamed_operations(ROOT, openapi)
    no_spec = spec_unnamed_failures(unnamed, SPEC_UNNAMED_BASELINE)
    print(f"  operations no spec names: {len(unnamed)}; baseline: {len(SPEC_UNNAMED_BASELINE)}")
    if no_spec:
        print(f"\n  {len(no_spec)} route(s) no spec names (add a behaviour line naming the path or operation id, with its app plan):")
        for endpoint in no_spec:
            print(f"      {endpoint}")

    entry_failures = ledger_failures(KNOWN_GAPS, ROOT, NO_SPEC_MAX) + app_reach_failures(KNOWN_GAPS, actions_in_app())
    if entry_failures:
        print(f"\n  {len(entry_failures)} ledger entr(y/ies) to fix in check_endpoint_coverage_matrix_known_gaps.json:")
        for failure in entry_failures:
            print(f"      {failure}")
        return 1

    if new:
        print(f"\n  {len(new)} new endpoint wiring gap(s):")
        for endpoint in new:
            row = found[endpoint]
            print(
                f"      {endpoint}  <-  store={'Y' if row.store else 'N'}, "
                f"cli={'Y' if row.cli else 'N'}"
            )
        return 1

    if no_spec or stale:
        return 1

    print("\n✓ No endpoint wiring gaps beyond the seeded baseline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
