"""#8515: ContentView's main-content body and the main scene body delegate to small named types, each held under a bound.

A body's stack use cannot be measured without a Debug launch, so this reads the sources and bounds each body's code lines.
"""
import re
from pathlib import Path

APP = Path(__file__).resolve().parents[4] / "fichero/fichero"
MAX_CODE_LINES = 60


def _code_lines(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip() and not line.strip().startswith("//"))


def _region(path: str, start: str, end: str) -> str:
    src = (APP / path).read_text()
    i = src.index(start)
    return src[i : src.index(end, i)]


def test_main_content_view_mounts_the_inspector_column_as_its_own_view():
    body = _region("Views/Shell/ContentView/Layout/ContentView+RootLayout.swift", "var mainContentView: some View {", "/// What ⌃⌘R would do now.")
    assert "ContentViewColumnInspector(host: self)" in body
    assert "libraryServiceEnvironment" not in body
    assert _code_lines(body) <= MAX_CODE_LINES
    column = (APP / "Views/Shell/ContentView/Layout/Compact/ContentViewColumnInspector.swift").read_text()
    assert "struct ContentViewColumnInspector: View" in column
    assert re.search(r"^#Preview", column, re.M)


def test_the_main_scene_body_delegates_its_menus_to_named_commands():
    body = _region("FicheroApp.swift", "    var body: some Scene {", "// Duplicate Window (#2262")
    assert "AppAndWindowMenuCommands(" in body and "EditOrganiseSection()" in body
    assert _code_lines(body) <= MAX_CODE_LINES
    assert "struct AppAndWindowMenuCommands: Commands" in (APP / "App/Menus/Scene/AppAndWindowMenuCommands.swift").read_text()
    assert "struct EditOrganiseSection: View" in (APP / "App/Menus/Scene/EditOrganiseSection.swift").read_text()
