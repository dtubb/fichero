"""CodeQL py/incomplete-url-substring-sanitization: a Zenodo address is judged by its host, not by a string ending."""
import pytest

from fichero_server.recipes.discovery import parse_model_address


def test_a_zenodo_record_url_on_the_real_host_parses():
    assert parse_model_address("https://zenodo.org/records/123") == ("zenodo", "10.5281/zenodo.123")


@pytest.mark.parametrize("host", ["evilzenodo.org", "notzenodo.org", "zenodo.org.evil.example"])
def test_a_lookalike_host_is_refused(host):
    with pytest.raises(ValueError):
        parse_model_address(f"https://{host}/records/123")
