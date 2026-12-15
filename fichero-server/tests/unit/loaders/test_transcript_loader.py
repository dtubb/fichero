"""#975: subtitle files ingest as timecoded segments with clean dialog as page_content."""
from __future__ import annotations

import asyncio
import json

from fichero_server.loaders.document_loader import DocumentLoader
from fichero_server.loaders.transcript_loader import parse_transcript

SRT = """1
00:00:01,000 --> 00:00:03,500
<i>Good morning.</i>

2
00:01:02,250 --> 00:01:04,000
SPEAKER 1: Shall we begin?
"""

VTT = """WEBVTT

NOTE a comment

00:01.000 --> 00:03.500
<v Ana>Good morning.</v>

01:00:02.250 --> 01:00:04.000 align:start
Shall we begin?
"""

SBV = """0:00:01.000,0:00:03.500
Good morning.

0:01:02.250,0:01:04.000
Shall we begin?
"""


def test_srt_segments_and_speaker():
    segs = parse_transcript(SRT, ".srt")
    assert segs[0] == {"start_ms": 1000, "end_ms": 3500, "text": "Good morning."}
    assert segs[1] == {"start_ms": 62250, "end_ms": 64000, "speaker": "SPEAKER 1", "text": "Shall we begin?"}


def test_vtt_voice_tag_short_and_hour_timestamps():
    segs = parse_transcript(VTT, ".vtt")
    assert segs[0] == {"start_ms": 1000, "end_ms": 3500, "speaker": "Ana", "text": "Good morning."}
    assert (segs[1]["start_ms"], segs[1]["end_ms"]) == (3_602_250, 3_604_000)


def test_sbv():
    assert [s["start_ms"] for s in parse_transcript(SBV, ".sbv")] == [1000, 62250]


def test_diarization_json():
    data = json.dumps({"segments": [{"start": 1.0, "end": 2.5, "speaker": "SPEAKER_00", "text": " Hello "}]})
    assert parse_transcript(data, ".json") == [
        {"start_ms": 1000, "end_ms": 2500, "speaker": "SPEAKER_00", "text": "Hello"}
    ]


def test_loader_gives_clean_text_and_a_transcript_artifact(tmp_path):
    path = tmp_path / "talk.srt"
    path.write_text(SRT)
    content = asyncio.run(DocumentLoader().load(path))
    assert content.text == "Good morning.\nShall we begin?"
    (payload,) = content.metadata["_kreuzberg_artifacts"]
    assert payload["artifact_type"] == "transcript"
    assert len(payload["data"]["segments"]) == 2


def test_plain_text_transcripts_stay_flat(tmp_path):
    path = tmp_path / "talk.txt"
    path.write_text("00:00:01 hello\n")
    content = asyncio.run(DocumentLoader().load(path))
    assert content.text == "00:00:01 hello\n"
    assert "_kreuzberg_artifacts" not in content.metadata


def test_an_srt_beside_a_recording_of_the_same_name_becomes_that_recordings_segments(db, tmp_path):
    import shutil

    from fichero_server.importers.ingest import IngestMode, ingest_file
    from fichero_server.models import Artifact
    from tests.fixture_paths import SAMPLE_FILES_DIR

    recording = tmp_path / "talk.mp3"
    shutil.copy(SAMPLE_FILES_DIR / "sample.mp3", recording)
    (tmp_path / "talk.srt").write_text(SRT)

    doc = ingest_file(recording, mode=IngestMode.COPY, db=db, auto_embed=False)

    assert doc.page_content == "Good morning.\nShall we begin?"
    assert "no_text_reason" not in doc.metadata
    (artifact,) = [a for a in db.all(Artifact) if a.document_id == doc.id]
    assert artifact.artifact_type == "transcript"
    assert [s["start_ms"] for s in artifact.data["segments"]] == [1000, 62250]


def test_a_subtitle_file_beside_a_picture_of_its_name_is_not_attached(db, tmp_path):
    import shutil

    from fichero_server.importers.ingest import IngestMode, ingest_file
    from tests.fixture_paths import SAMPLE_FILES_DIR

    picture = tmp_path / "talk.jpg"
    shutil.copy(SAMPLE_FILES_DIR / "sample.jpg", picture)
    (tmp_path / "talk.srt").write_text(SRT)

    assert not ingest_file(picture, mode=IngestMode.COPY, db=db, auto_embed=False).page_content


def _recording(folder, name="talk.mp3"):
    import shutil

    from tests.fixture_paths import SAMPLE_FILES_DIR

    shutil.copy(SAMPLE_FILES_DIR / "sample.mp3", folder / name)
    return folder / name


def test_a_folder_imports_the_paired_subtitle_file_as_the_recordings_text_and_not_as_a_document(db, tmp_path):
    from fichero_server.importers.ingest import IngestMode, ingest_folder

    folder = tmp_path / "interviews"
    folder.mkdir()
    _recording(folder)
    (folder / "talk.srt").write_text(SRT)
    (folder / "notes.srt").write_text(SRT)  # no recording of its name: a document of its own

    docs = ingest_folder(folder, mode=IngestMode.COPY, db=db, auto_embed=False)

    by_name = {doc.name: doc for doc in docs if doc.path}
    assert sorted(by_name) == ["notes.srt", "talk.mp3"]
    assert by_name["talk.mp3"].page_content == "Good morning.\nShall we begin?"


def test_a_diarization_json_beside_a_recording_becomes_its_segments_with_their_speakers(db, tmp_path):
    from fichero_server.importers.ingest import IngestMode, _is_sidecar_file, ingest_file
    from fichero_server.models import Artifact

    recording = _recording(tmp_path)
    diarization = tmp_path / "talk.json"
    diarization.write_text(json.dumps({"segments": [
        {"start": 1.0, "end": 2.5, "speaker": "SPEAKER_00", "text": "Good morning."},
        {"start": 3.0, "end": 4.0, "speaker": "SPEAKER_01", "text": "Shall we begin?"},
    ]}))

    doc = ingest_file(recording, mode=IngestMode.COPY, db=db, auto_embed=False)

    assert doc.page_content == "Good morning.\nShall we begin?"
    assert doc.metadata["transcript_source"] == "talk.json"
    (artifact,) = [a for a in db.all(Artifact) if a.document_id == doc.id]
    assert [s["speaker"] for s in artifact.data["segments"]] == ["SPEAKER_00", "SPEAKER_01"]
    assert _is_sidecar_file(diarization)


def test_a_json_of_the_recordings_name_that_holds_no_segments_is_left_alone(db, tmp_path):
    from fichero_server.importers.ingest import IngestMode, _is_sidecar_file, ingest_file

    recording = _recording(tmp_path)
    other = tmp_path / "talk.json"
    other.write_text(json.dumps({"title": "A talk", "year": 1962}))

    doc = ingest_file(recording, mode=IngestMode.COPY, db=db, auto_embed=False)

    assert not doc.page_content
    assert doc.metadata["no_text_reason"]
    assert not _is_sidecar_file(other)
    for not_segments in ("5", "{broken", json.dumps([{"start": None, "text": "x"}])):
        other.write_text(not_segments)
        assert not _is_sidecar_file(other), not_segments


def test_a_subtitle_file_with_no_cue_beside_a_recording_is_still_a_document(tmp_path):
    from fichero_server.importers.ingest import _is_sidecar_file

    _recording(tmp_path)
    (tmp_path / "talk.srt").write_text("not a subtitle file\n")

    assert not _is_sidecar_file(tmp_path / "talk.srt")
