# Licences of the benchmark datasets

No dataset text is committed. Each file is downloaded on demand into the cache directory and checked against a pinned sha256 (`datasets.py`).

- Universal Dependencies treebanks (Spanish-GSD, English-EWT, Portuguese-GSD, French-GSD, Latin-Perseus): each treebank's own licence (CC BY-SA 4.0 or CC BY-NC-SA 4.0), stated in its repository README. Fetched, not redistributed.
- WikiANN (es, en, pt, fr, la): ODC-BY 1.0 for the annotations over Wikipedia text (CC BY-SA). Fetched, not redistributed.
- `data/colonial_es.json` (the colonial-Spanish gold set, committed): 28 paragraphs of Bernal Díaz del Castillo, *Verdadera historia de los sucesos de la conquista de la Nueva-España* (Madrid, 1795 edition), taken from Project Gutenberg eBook #64945. The author died in 1584 and the edition is old, so the text is in the public domain; Project Gutenberg's licence allows reuse of its eBooks. Five paragraphs also appear as OCR-noise variants made by a fixed rule (u/v, long s, abbreviations, joined words). The annotations (entities, one id per person across spelling variants, statements with dates) are written for this repository and carry its licence. Rows the annotator could not settle are marked `doubtful` and left out of scoring.
- CODEA (Corpus de documentos españoles anteriores a 1800): not used. Its licence was not confirmed as open, and the set takes no text whose licence is unchecked.

Not yet added: MultiCoNER, WikiNEuRal, CoNLL-2002, SMiLER, RED-FM, BenchIE, CorefUD, Mewsli-9, HIPE-2022; check each licence before adding a loader.
