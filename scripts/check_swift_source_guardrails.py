#!/usr/bin/env python3
"""Python twin of the Swift suites that only read app source (#7325).

These Swift suites open `.swift` text under `fichero/fichero` and assert on it;
they name no app type and need no host. Run as Swift tests they cost a 40-minute
train to say "line 26 of a view reads a non-optional environment object"
(2026-12-07: observable 1.3 and engine-startup 1.2). This script applies the
same rules in seconds, in the guards rung, on a step's own range. The Swift
tests stay as they are.

The twinned suites, each told apart by reading nothing but `AppSource` text
(no app type, no `@MainActor`, no host):

  EnvironmentOptionalObservableGuardrailTests   (allowlist and fixed readers read from the Swift file)
  IOSTargetMacOnlyTypesGuardrailTests
  KGFilterBarGuardrailTests
  KGFooterCollapseGuardrailTests
  DeadPaneKindOverridesGuardrailTests
  LibraryPointerGuardrailTests
  ModelRowSourceGuardrailTests
  WorkspaceOneSystemGuardrailTests
  WorkspacesMenuNoSecondDefinitionGuardrailTests

The one allowlist and the fixed readers (EnvironmentOptionalObservableGuardrailTests.allowlist
and .fixedOptionalReaders) are parsed out of the Swift test, so there is one copy. Every violation prints as
`file:line message`.

Exit codes: 0 clean, 1 a violation (or a stale allowlist entry), 2 BLIND.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from _check_floor import require_scan_floor
from _scan_files import scan_rglob

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "fichero" / "fichero"
TESTS = ROOT / "fichero" / "Tests" / "Unit" / "general"
ENV_TEST = TESTS / "Views" / "Shell" / "EnvironmentOptionalObservableGuardrailTests.swift"

Finding = tuple[str, int, str]  # (relative path, 1-based line, message)

SCANNED_DIRS = ["Views/Shell/Toolbar", "Views/Inspector", "Views/Workflow/Inspector"]


def _text(app: Path, rel: str) -> str:
    return (app / rel).read_text(encoding="utf-8")  # a missing file raises: loud


def code_only(source: str) -> str:
    """AppSource.codeOnly: drop lines whose trimmed text starts with `//`."""
    return "\n".join(ln for ln in source.split("\n") if not ln.strip().startswith("//"))


def _code(app: Path, rel: str) -> str:
    return code_only(_text(app, rel))


def swift_files(app: Path, under: str = "") -> list[Path]:
    return sorted(scan_rglob(app / under, "*.swift"))


def rel(app: Path, path: Path) -> str:
    return path.relative_to(app).as_posix()


def _line_of(source: str, needle: str) -> int:
    i = source.find(needle)
    return source.count("\n", 0, i) + 1 if i >= 0 else 1


# --- EnvironmentOptionalObservableGuardrailTests -------------------------------

_OBSERVABLE = re.compile(r"@Observable\b[\s\S]{0,200}?\bclass\s+([A-Za-z0-9_]+)")
_ENV_MINT = re.compile(r"@Environment\(([A-Za-z0-9_]+)\.self\)")
_VAR_ON_LINE = re.compile(r"\bvar\s+\w+")
_VAR_NAME = re.compile(r"\bvar\s+(\w+)")


def observable_classes(app: Path) -> set[str]:
    names: set[str] = set()
    for f in swift_files(app):
        names.update(_OBSERVABLE.findall(f.read_text(encoding="utf-8", errors="ignore")))
    return names


def non_optional_reads(app: Path, observable: set[str]) -> dict[str, Finding]:
    """key `path:line Type->prop` -> finding, as the Swift test builds its keys."""
    found: dict[str, Finding] = {}
    for d in SCANNED_DIRS:
        if not (app / d).is_dir():
            continue
        for f in swift_files(app, d):
            lines = f.read_text(encoding="utf-8", errors="ignore").split("\n")
            r = rel(app, f)
            for i, line in enumerate(lines):
                m = _ENV_MINT.search(line)
                if not m or m.group(1) not in observable:
                    continue
                decl = None
                if _VAR_ON_LINE.search(line[m.end():]):
                    decl = line
                else:
                    j = i + 1
                    while j < len(lines) and (not lines[j].strip() or lines[j].strip().startswith("//")):
                        j += 1
                    if j < len(lines):
                        decl = lines[j]
                if decl is None or "?" in decl:
                    continue
                nm = _VAR_NAME.search(decl)
                prop = nm.group(1) if nm else "?"
                key = f"{r}:{i + 1} {m.group(1)}->{prop}"
                found[key] = (r, i + 1, f"non-optional @Environment({m.group(1)}.self) read; "
                              "toolbar/inspector boundaries do not inherit the window environment (#4703)")
    return found


def swift_allowlist(env_test: Path) -> set[str]:
    src = env_test.read_text(encoding="utf-8")
    start = src.index("private static let allowlist: Set<String> = [")
    end = src.index("\n    ]", start)
    return set(re.findall(r'^\s*"([^"]+)",?\s*$', src[start:end], re.M))


def swift_fixed_readers(env_test: Path) -> list[tuple[str, int]]:
    src = env_test.read_text(encoding="utf-8")
    start = src.index("private static let fixedOptionalReaders: [FixedReader] = [")
    end = src.index("\n    ]", start)
    readers = [(f, int(n)) for f, n in re.findall(r'FixedReader\(file: "([^"]+)", line: (\d+)\)', src[start:end])]
    if not readers:
        raise ValueError("no FixedReader found in fixedOptionalReaders")  # loud: a changed shape must not read as clean
    return readers


def check_environment_optional(app: Path, env_test: Path) -> list[Finding]:
    found = non_optional_reads(app, observable_classes(app))
    allow = swift_allowlist(env_test)
    out = [f for k, f in sorted(found.items()) if k not in allow]
    for k in sorted(allow - found.keys()):
        m = re.match(r"(.+?):(\d+) ", k)
        out.append((m.group(1), int(m.group(2)),
                    f"stale allowlist entry '{k}': it no longer violates; remove it from "
                    "EnvironmentOptionalObservableGuardrailTests.allowlist"))
    for r, line in swift_fixed_readers(env_test):
        lines = _text(app, r).split("\n")
        if line > len(lines):
            out.append((r, line, "pinned reader line is gone; update the pin"))
            continue
        mint = lines[line - 1]
        if "@Environment(WorkflowExecutionObserver.self)" not in mint:
            out.append((r, line, "expected @Environment(WorkflowExecutionObserver.self); the pin drifted"))
            continue
        decl = mint if "var " in mint else (lines[line] if line < len(lines) else "")
        if "?" not in decl:
            out.append((r, line, "WorkflowExecutionObserver read regressed to non-optional (#4703)"))
    return out


# --- the one-line rules ---------------------------------------------------------

def check_ios_target(app: Path) -> list[Finding]:
    out: list[Finding] = []
    for name in ("EmbeddedBackendService.swift", "EmbeddedBackendService+Lifecycle.swift"):
        r = f"Services/{name}"
        lines = _text(app, r).split("\n")
        for i, line in enumerate(lines):
            if "backendProcess" not in line:
                continue
            prev = next((ln.strip() for ln in reversed(lines[:i]) if ln.strip()), None)
            if prev != "#if os(macOS)":
                out.append((r, i + 1, "uses backendProcess (a macOS-only Process) outside #if os(macOS) (#5322)"))
    return out


def _absent(app: Path, rel_path: str, needles: list[str], why: str, out: list[Finding]) -> str:
    src = _code(app, rel_path)
    for n in needles:
        if n in src:
            out.append((rel_path, _line_of(_text(app, rel_path), n), f"{why}: contains `{n}`"))
    return src


def check_kg_filter_bar(app: Path) -> list[Finding]:
    out: list[Finding] = []
    for p in ("Views/Library/ViewModes/Table/EntitiesLibraryContent.swift",
              "Views/Library/ViewModes/Table/ClaimsLibraryContent.swift"):
        _absent(app, p, ["filterBar", "PaneFilterBar("], "#4856 a content view draws its own filter bar", out)
    bar_p = "Views/Library/LibraryView+MiniToolbar.swift"
    bar = _code(app, bar_p)
    if bar.count('accessibilityID: "kgContentFilterField"') != 1:
        out.append((bar_p, 1, "there must be exactly ONE kgContentFilterField definition"))
    if 'effectiveContentKind == .claims ? "Filter claims" : "Filter entities"' not in bar:
        out.append((bar_p, 1, "the shared filter placeholder expression is gone"))
    foot_p = "Views/Library/LibraryView+BottomActionBar.swift"
    _absent(app, foot_p, ["kgContentFilterControls"], "the old filter slot is back", out)
    footer = _code(app, foot_p)
    head = "private var essentialBarButtons: some View {"
    if head not in footer:
        out.append((foot_p, 1, "essentialBarButtons not found"))
        return out
    scope = footer.split(head)[-1].split("\n    }")[0]
    line = _line_of(_text(app, foot_p), head)
    for needle, want in (("if effectiveContentKind == .documents {", 1), ("} else {", 1),
                         ("performAdd()", 2), ("Button { performAdd() }", 1)):
        if scope.count(needle) != want:
            out.append((foot_p, line, f"essentialBarButtons must hold `{needle}` {want}x"))
    return out


def check_kg_footer_collapse(app: Path) -> list[Finding]:
    out: list[Finding] = []
    foot_p = "Views/Library/LibraryView+BottomActionBar.swift"
    head = "private var essentialBarButtons: some View {"
    tier = code_only(_text(app, foot_p)).split(head)
    if len(tier) < 2:
        out.append((foot_p, 1, "essentialBarButtons not found"))
    elif "kgContentFilterControls" in tier[1].split("\n    }")[0]:
        out.append((foot_p, _line_of(_text(app, foot_p), head),
                    "the filter must not be in the always-inline essential tier"))
    for p in (foot_p, "Views/Library/LibraryView+MiniToolbar.swift"):
        _absent(app, p, ["showingKgFilterPopover"], "the filter went back to a popover", out)
    return out


def check_dead_pane_overrides(app: Path) -> list[Finding]:
    p = "Views/Shell/ContentView/ContentView+LayoutChooser.swift"
    return _list_absent(app, p, ["paneKindOverrides: paneKindOverrides",
                                 "paneKindOverrides = snapshot.paneKindOverrides"],
                        "the dead paneKindOverrides field is populated again", raw=True)


def _list_absent(app: Path, p: str, needles: list[str], why: str, raw: bool = False) -> list[Finding]:
    out: list[Finding] = []
    src = _text(app, p) if raw else _code(app, p)
    for n in needles:
        if n in src:
            out.append((p, _line_of(_text(app, p), n), f"{why}: contains `{n}`"))
    return out


def check_library_pointer(app: Path) -> list[Finding]:
    files = swift_files(app, "Views")
    require_scan_floor(len(files), 50, "Swift view files (1149 on 2026-12-07)")
    out: list[Finding] = []
    for f in files:
        raw = f.read_text(encoding="utf-8")
        if "LibraryManager.shared.currentLibraryId" in code_only(raw):
            out.append((rel(app, f), _line_of(raw, "LibraryManager.shared.currentLibraryId"),
                        "reads the app-wide current-library pointer; use windowState.libraryId (#4860)"))
    return out


def check_workspaces_menu(app: Path) -> list[Finding]:
    out: list[Finding] = []
    for p in ("App/Menus/ViewMenuPaneSections.swift", "Views/Shell/ContentView/ContentView+LayoutChooser.swift"):
        out += _list_absent(app, p, ["var workspaceLayoutsSection", "var savedWorkspaceSection",
                                     "var deleteWorkspaceMenu", "var toolbarButtonsMenu"],
                            "the menu re-declares its own workspace sections")
    out += _list_absent(app, "App/Menus/WorkspacesMenuBody.swift",
                        ["Toolbar Buttons", "toolbarItemToggle", "setToolbarVisibility"],
                        "the Workspaces menu has a Toolbar Buttons submenu again")
    return out


def check_workspace_one_system(app: Path) -> list[Finding]:
    out: list[Finding] = []
    for f in swift_files(app):
        raw = f.read_text(encoding="utf-8")
        r = rel(app, f)
        for n in ("enum BuiltInWorkspace ", "enum BuiltInWorkspace:", "enum BuiltInWorkspace{"):
            if n in raw:
                out.append((r, _line_of(raw, n), "the legacy BuiltInWorkspace enum is back (workspaces.one-system)"))
        if "applyBuiltIn" in raw:
            out.append((r, _line_of(raw, "applyBuiltIn"), "the retired applyBuiltIn verb is back"))
    out += _list_absent(app, "Views/Shell/ContentView/Layout/ContentView+SidebarLayout.swift",
                        ["paneComposition(", "PaneList.forLayout("], "a second centre renderer returned", raw=True)
    out += _list_absent(app, "App/Menus/WorkspacesMenuBody.swift", ["BuiltInWorkspace.allCases"],
                        "the menu iterates the retired enum", raw=True)
    out += _list_absent(app, "Views/Shell/ContentView/ContentView.swift", ["var activePaneList: PaneList?"],
                        "activePaneList is Optional again", raw=True)
    for p in ("App/Menus/ViewMenuPaneSections.swift", "App/Menus/WorkspacesMenuBody.swift",
              "Views/Shell/ContentView/ContentView+LayoutChooser.swift"):
        s = _code(app, p)
        if "BuiltInWorkspaceLayout.allCases" in s and "WindowLayoutPreset.allCases" in s:
            out.append((p, 1, "presents both the workspace system and a parallel layout preset system"))
    return out


_STRUCT = re.compile(r"struct\s+(\w+)[^{]*:\s*[^{]*\bView\b[^{]*\{")
MODEL_ROW_FILE = "Views/Shell/Toolbar/SharedModelPicker/SharedModelRow.swift"


def _balanced(src: str, open_at: int) -> str | None:
    depth = 0
    for i in range(open_at, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return src[open_at:i + 1]
    return None


def check_model_row(app: Path) -> list[Finding]:
    out: list[Finding] = []
    for f in swift_files(app, "Views"):
        r = rel(app, f)
        if r == MODEL_ROW_FILE:
            continue
        raw = f.read_text(encoding="utf-8")
        src = code_only(raw)
        for m in _STRUCT.finditer(src):
            body = _balanced(src, m.end() - 1)
            if body and "ModelFamilyMark(" in body and "isCurrent" in body and "checkmark" in body:
                out.append((r, _line_of(raw, f"struct {m.group(1)}"),
                            f"struct {m.group(1)} is a second model row; render SharedModelRow"))
    return out


CHECKS = [check_ios_target, check_kg_filter_bar, check_kg_footer_collapse, check_dead_pane_overrides,
          check_library_pointer, check_workspaces_menu, check_workspace_one_system, check_model_row]


def run(app: Path = APP, env_test: Path = ENV_TEST) -> list[Finding]:
    if not app.is_dir():
        print(f"BLIND: app source root missing: {app}", file=sys.stderr)
        sys.exit(2)
    # 1896 files on 2026-12-07; floor is half.
    require_scan_floor(len(swift_files(app)), 900, "app Swift files (1896 on 2026-12-07)")
    out = check_environment_optional(app, env_test)
    for c in CHECKS:
        out += c(app)
    return out


def main() -> int:
    findings = run()
    if not findings:
        print("swift source guardrails: clean.")
        return 0
    print(f"swift source guardrails FAILED: {len(findings)} finding(s) (the Swift suites would be red):\n")
    for r, line, msg in findings:
        print(f"  fichero/fichero/{r}:{line}  {msg}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
