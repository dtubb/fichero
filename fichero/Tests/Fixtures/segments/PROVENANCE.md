# Provenance of the fixtures in this folder

Each entry names a file and says where its content came from and under which licence. `scripts/check_fixture_provenance.py`
fails a file under a `tests/fixtures` or `Tests/Fixtures` folder that no `PROVENANCE.md` names (#8187).

- `kraken_line_only_c01_012_right.route.json`: the structure (48 line segments in one flat pass, their ids, rects,
  polygons, baselines, confidences and the 11 lines with no reading) was recorded from the dev engine's
  `GET /api/segments/document/{id}` for a page Kraken segmented and read (#5504). The readings are synthetic: a
  Spanish deed of sale for a town plot, written for this fixture in 2026-12 (#8187), replacing the transcription of
  an archival page. They keep, line by line, what the original readings had: which lines are empty, which end in a
  hyphen, the eight decomposed combining accents (NFD), and OCR-style misspellings. The pass text is the lines joined
  with newlines, as before. Licence: written for this repository, under its AGPL-3.0 licence.
