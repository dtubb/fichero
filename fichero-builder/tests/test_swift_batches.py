"""local.tests.core-first: the train's Swift selection runs `swift test` on the core package for any change under it (no app host),
and the app-hosted rungs only for the changed app areas."""
from __future__ import annotations

from fichero_builder import train

BP, CORE, API = ("fichero/",), "fichero/fichero-core", "fichero/fichero-api-client"
NO_UI = lambda f: False  # noqa: E731


def test_a_core_only_change_runs_swift_test_and_no_app_host_batch():
    names = train.names_for([f"{CORE}/Sources/FicheroCore/Foo.swift", f"{CORE}/Tests/FicheroCoreTests/FooTests.swift"], BP, NO_UI, ui_smoke=True, core=(CORE, API), core_run=True)
    assert "swift-core" in names
    assert not {"swift-tests", "ui", "ui-smoke"} & set(names)


def test_an_app_change_keeps_the_app_hosted_rungs_and_adds_swift_core_only_beside_a_package_change():
    app = train.names_for(["fichero/fichero/Views/A.swift"], BP, NO_UI, ui_smoke=True, core=(CORE, API))
    assert "swift-tests" in app and "swift-core" not in app
    both = train.names_for(["fichero/fichero/Views/A.swift", f"{API}/Sources/B.swift"], BP, NO_UI, core=(CORE, API), core_run=True)
    assert "swift-tests" in both and "swift-core" in both


def test_no_package_means_no_swift_core_rung():
    assert "swift-core" not in train.names_for(["fichero/fichero/Views/A.swift"], BP, NO_UI)


def test_a_pins_only_change_picks_swift_core_through_the_rungs_own_test():
    from fichero_builder import check_tool
    files = [check_tool.SWIFT_CORE_RESOLVED]
    run = check_tool.swift_core_required(files, [CORE, API])
    assert run and "swift-core" in train.names_for(files, BP, NO_UI, core=(CORE, API), core_run=run)
