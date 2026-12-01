"""A segment's transcriptions, each with its own language, script and level (#4764).

Spec: `docs/contributor_manual/specs/source/segment-representations.md`. Behaviours
`segment.read.transcriptions` and `segment.test.transcription-language`.

WHY: a gloss in a second language is a second transcription of the same line. If the list gave each
reading the segment's language, or only the newest reading, the gloss would read as the main text's
language or not be there at all. `GET /api/segments/{segment_id}/readings?kind=transcription` is the
read; this pins what it carries.
"""

from __future__ import annotations

import pytest

from tests.unit.api.test_segment_representations_read import _line, _page, _read

pytestmark = pytest.mark.source_model


def test_two_transcriptions_keep_their_own_language_and_script_newest_first(db, client):
    doc = _page(db)
    line = _line(db, doc)
    line.language, line.script = "es", "Latn"
    db.save(line)
    plain = _read(db, line, "en el nombre")
    latin = _read(db, line, "in nomine", language="la", script="Latn")
    greek = _read(db, line, "ἐν ὀνόματι", language="grc", script="Grek", level="regularised")

    answered = client.get(f"/api/segments/{line.id}/readings", params={"kind": "transcription"})
    assert answered.status_code == 200, answered.text
    items = answered.json()["items"]
    assert [item["id"] for item in items] == [greek, latin, plain]  # newest first
    by_id = {item["id"]: item for item in items}
    assert (by_id[latin]["language"], by_id[latin]["script"]) == ("la", "Latn")
    assert (by_id[greek]["language"], by_id[greek]["script"], by_id[greek]["level"]) == ("grc", "Grek", "regularised")
    # The segment's own language is not copied onto a reading that states none.
    assert (by_id[plain]["language"], by_id[plain]["script"]) == (None, None)
    for item in items:
        assert item["provenance_kind"] == "human" and item["created_at"]
