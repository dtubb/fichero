# Rulings 2026-10-17 (the maintainer, via the manager, ~09:00)

- #5451 (planner seam): the hand/print seam is confirmed as a START, not the end. "Hand" is not fixed to Kraken: hand may
  go to Kraken, a cloud model, or an MLX model. These are A/B-tested (bake-off) and the result helps the person decide;
  the recipe also looks for good models online (HF, Zenodo). Read the spec (source/models-chains-and-projects.md,
  bake-off / model candidates entries) and build the seam so the hand route is a candidate list, not a constant.
- #5572 (language detection): C. Heuristic final now (delete cld3 import, answer 'not reliable' instead of 'en', one
  function); a real detector later as a model card the recipe offers.
- #5637 (statements tier): not parser-or-nothing. Candidates for Find statements are the spaCy triples, Apple
  Intelligence, and text models such as Claude or Qwen; same bake-off pattern as reading (cost shown first). Default
  when no text model is installed: the free local candidates (spaCy, Apple) run; a model is offered.
- #5521 (names over unread pages): yes, fail visibly; the batch carries on and reports the count.
- #5528 (embedding tests): NO skips. Get the model onto the test machines and run the tests. Rule 0 stands.
- #5486 / #5467 (page text): page text = the CHOSEN reading (option 1), and more to the point the page text is
  CONSTRUCTED FROM ITS SEGMENTS (lines), not stored as a separate blob that a round overwrites. Build it that way.
- #4080 (hardware gate): owned by local_models / runtimes; llm/ asks it.

Still open (longer, for the report notes): #5652 menus x4, #5648 x4, #5718 x2, #5675, #5704, #5643, #5692, #5696, #5700.
