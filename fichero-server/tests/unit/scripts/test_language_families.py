"""spec: testing-constitution — Article 12b: every script family in the source model spec has a synthetic fixture whose
names, dates and places occur verbatim in its sentences."""
from __future__ import annotations

import pytest

from tests.language_families import FAMILIES, family_samples, read_families


def test_the_registry_lists_the_five_families():
    assert FAMILIES == ["latin-ltr", "rtl-bidi", "no-space", "vertical", "abugida"]


def test_a_spec_without_the_table_is_refused(tmp_path):
    spec = tmp_path / "s.md"
    spec.write_text("# nothing\n")
    with pytest.raises(AssertionError):
        read_families(spec)


@pytest.mark.parametrize("family", FAMILIES)
def test_every_sample_holds_its_name_date_and_place(family):
    for sample in family_samples(family):
        for key in ("name", "date", "place"):
            assert sample[key] in sample["text"], (family, sample["lang"], key)
