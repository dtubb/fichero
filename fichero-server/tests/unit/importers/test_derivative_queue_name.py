"""Pins `derivatives.queue_name`: the activity row for a page-preparation run names the project and the count, never
only its kind (`activity.pane.names-what-it-works-on`).

Pure string in, string out: no library is opened.
"""

from __future__ import annotations

from fichero_server.importers.derivatives import queue_name


def test_the_row_names_the_project_and_the_count():
    """Normal input: the project is the library's file stem and the count uses thousands separators."""
    assert (
        queue_name("Libraries/Letters.fichero", 2618)
        == "Prepare pages · Letters · 2,618"
    )


def test_no_library_name_and_no_pages_still_give_a_readable_row():
    """Edge: an empty library path falls back to "this project"; a zero total is written as 0."""
    assert queue_name("", 0) == "Prepare pages · this project · 0"
