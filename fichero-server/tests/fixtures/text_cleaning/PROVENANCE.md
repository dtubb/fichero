# Provenance of the fixtures in this folder

Each entry names a file and says where its content came from and under which licence. `scripts/check_fixture_provenance.py`
fails a file under a `tests/fixtures` or `Tests/Fixtures` folder that no `PROVENANCE.md` names (#8187).

- `book_pages_raw.txt`: four pages of synthetic book prose, written for this fixture in 2026-12 (#8187), replacing
  text extracted from a copyrighted book's PDF. It keeps that extraction's shape line for line (164 lines, the same
  line-end hyphens and trailing spaces): a running head and page numbers garbled by the PDF's font encoding and
  repeated on every page, `@` for the `Th` ligature, `A` for `ff` and `G` for `ffi`, the `ﬁ` and `ﬂ` ligature
  characters, words split by stray spaces (`in de pen dent`), doubled spaces, glued footnote markers (`.”Q`, `HT`),
  garbled digits, and two garbled section headings. Licence: written for this repository, under its AGPL-3.0 licence.
