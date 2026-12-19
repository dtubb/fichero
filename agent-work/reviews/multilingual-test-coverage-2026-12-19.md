# Multilingual test coverage, 2026-12-19

Source: `python3 scripts/check_multilingual_test_ratchet.py --report` over `fichero-server/tests` (2,859 `test_*.py` files).
A file is text-touching when it mentions tokenising, transcription, OCR, translation, bidi, unicode, diacritics,
segmentation or language; it is multilingual when it imports `tests.language_families` and so runs over every family in
the source model spec's "Supported script families" table (Testing Constitution, Article 12b).

Result: no existing test file runs over all five families (latin-ltr, rtl-bidi, no-space, vertical, abugida). The only
multilingual files are the two added with the helper (`test_language_families.py` and the guard's own test, which has no
gap). 983 text-touching files run over fewer than all families; the guard baselines that count per spec.

| spec | text-touching test files | over all families | gap |
|---|---|---|---|
| (untagged) | 967 | 0 | 967 |
| kg-paragraph-realisation | 13 | 0 | 13 |
| entities-things-and-places-1-picture-and-statements | 1 | 0 | 1 |
| kg-readable-representation | 1 | 0 | 1 |
| recipe-designer | 1 | 0 | 1 |

Reading the table: 967 of the 983 gaps carry no `spec:` line, so the work to do first is tagging them; the 16 tagged
ones are kg-paragraph-realisation (13) and three single-file specs. The count is a heuristic over words, not a proof
that a file handles text: it over-counts files that mention "language" in passing. Steps of the spec-tagged areas have
no multilingual tests today.
