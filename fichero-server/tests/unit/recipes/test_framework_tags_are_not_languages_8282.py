"""`ms-no-tag-language` (#8282): a Hub listing's framework tag is never a language, even when it is also an ISO 639-3
code (`mlx` is Malfaxal, `jax` is Jambi Malay). A language comes only from a registered language code."""
from __future__ import annotations

from fichero_server.recipes import discovery


def _card(tags, library=None, languages=frozenset({"syr"})):
    model = {"modelId": "someone/syriac-htr-mlx", "pipeline_tag": "image-to-text", "tags": tags}
    if library:
        model["library_name"] = library
    return discovery._hf_card(model, "an OCR model", "runs on this Mac", languages, languages=languages)


def test_an_mlx_tag_does_not_replace_the_projects_syriac():
    languages = _card(["mlx", "image-to-text"], library="mlx").languages
    assert "syr" in languages and "mlx" not in languages


def test_a_framework_tag_beside_a_real_language_tag_keeps_only_the_language():
    assert discovery._hub_tags({"tags": ["mlx", "jax", "syr", "gguf", "onnx"]}) == frozenset({"syr"})


def test_a_listing_with_only_framework_tags_states_no_language():
    assert discovery._hub_tags({"tags": ["mlx", "jax"], "library_name": "mlx"}) is None


def test_a_tag_that_is_no_language_code_is_still_dropped():
    assert discovery._hub_tags({"tags": ["zzz", "es"]}) == frozenset({"es"})
