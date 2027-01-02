(AI generated. Not reviewed.)

# Signs

Sequence statistics over the lines of the pages named in `document_ids` (up to 500). Both routes are reads in
`api/routes/document/sign_sequences.py`. Pages the caller may not read are left out and counted in `withheld`, never
silently.

- `GET /api/signs/sequences/counts` — how often each sign occurs in the corpus, compared with `shuffles` shuffled
  corpora (default 100, at most 1000; 0 for none). `seed` fixes the shuffle: the same seed gives the same baseline.
  Answers `signs`, `lines`, `shuffles`, `seed` and `withheld`.
- `GET /api/signs/sequences/distribution` — two forms that differ by a component (`form_a`, `form_b`, one sign each),
  compared by position (first, last, middle, only) and by neighbours (`decipher.parts.distribution-test`). Fewer than
  `min_occurrences` of either form gives no verdict. Answers each form's distribution, their `shared_contexts` and
  `withheld`.
