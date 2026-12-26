"""#8515: ContentView's main-content body is split into small View types, each with a #Preview.

Source-level proxy: a SwiftUI body's stack use cannot be measured without a Debug app launch, so this holds the
split in place (each named piece is its own `View` struct with a preview, and `mainContentView` stays short).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
LAYOUT = ROOT / "fichero/fichero/Views/Shell/ContentView/Layout/ContentView+RootLayout.swift"

SUBVIEWS = ["ContentViewColumnInspector"]
MAIN_CONTENT_VIEW_MAX_LINES = 110


def test_each_subview_is_a_view_type_with_a_preview():
    src = (LAYOUT.parent / "Compact" / "ContentViewColumnInspector.swift").read_text()
    for name in SUBVIEWS:
        assert re.search(rf"^struct {name}: View\b", src, re.M), f"{name} is not its own View type"
        assert re.search(rf"^#Preview\(.*\) \{{\n\s*{name}\(", src, re.M), f"{name} has no #Preview"


def test_main_content_view_mounts_the_subviews_not_their_bodies():
    src = LAYOUT.read_text()
    start = src.index("var mainContentView: some View {")
    end = src.index("/// What ⌃⌘R would do now.")
    body = src[start:end]
    for name in SUBVIEWS:
        assert f"{name}(host: self)" in body
    assert "libraryServiceEnvironment" not in body
    assert body.count("\n") <= MAIN_CONTENT_VIEW_MAX_LINES
