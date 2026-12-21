# Benchmark scores of the free tier (#8183)

Scores of the engine's free tier (spaCy entities through the draft quality gate, `spacy_svo` statements) on the bench datasets, from
`python -m fichero_server.knowledge.bench <dataset>`. The history of every run is a CSV under the builder's state (`--history`); this file
keeps the figures worth reading. A number is only comparable with another run of the same dataset, model and scorer.

## colonial-es: the colonial-Spanish gold set (2026-12-21)

28 paragraphs of Bernal Díaz del Castillo, *Verdadera historia de los sucesos de la conquista de la Nueva-España* (Project Gutenberg #64945,
public domain), plus 5 of them again as OCR-noise variants (u/v, long s, abbreviations such as `Pº de Albarado`, joined words), 33 pages in all.
200 entity mentions (person, location, organization) with one id per person or place across spelling variants (`Pitalpitoque` and `Ovandillo`
are one id; `Pedro de Albarado` and `Pº de Albarado` are one id), and 63 statements, some with dates. The annotations were drafted with a model
and every row checked against its text; rows that stayed unsettled are marked `doubtful` in `bench/data/colonial_es.json` and are not scored.
The model is `es_core_news_sm` 3.8.0. Predicted mentions are merged by the engine's alias clustering (`spacy_ner.cluster_aliases`) over the whole set.

| step | metric | value |
|---|---|---|
| entities | precision / recall / F1 | 0.6318 / 0.6950 / **0.6619** |
| entities | type errors / missed / spurious rate | 0.125 / 0.18 / 0.2545 |
| entities | person F1 / location F1 / organization F1 | 0.7059 / 0.6143 / none (0 of 3 found) |
| merge | B-cubed precision / recall / F1 | 0.9693 / 0.8346 / **0.8969** |
| merge | wrong merges / wrong splits (pairs) | 16 / 238 |
| statements | precision / recall / F1 | 0.0481 / 0.0794 / **0.0599** |
| statements | wrong subject / relation / object rate | 0.0317 / 0.0 / 0.0476 |
| statements | missed / spurious rate | 0.8413 / 0.9038 |
| statements | name-only share of the written sentences | 0.0 |

The baseline the nightly ratchet holds (`bench/data/colonial_es_baseline.json`): entity F1 0.6619, merge F1 0.8969, statement F1 0.0599. A
run below any of the three fails `test_bench_colonial.py` (`-m bench_network`). Raising a baseline is a commit that shows the run; lowering one
is not allowed.

## ud and wikiann

Not scored here: the spaCy models for English, Portuguese, French and Latin, and the Spanish parser, are not installed on the builder's machines,
so those runs are reported as skipped, never as zero.
