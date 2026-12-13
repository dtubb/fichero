"""CodeQL py/bad-tag-filter: a script end tag may carry attributes or whitespace and still close the element."""
from fichero_server.workflows.tools.convert import sanitize_converted_markup


def test_a_script_closed_by_an_end_tag_with_junk_is_removed():
    out = sanitize_converted_markup("<p>a</p><script>alert(1)</script\t\n bar><p>b</p>", "html")
    assert "script" not in out.lower() and "alert" not in out
