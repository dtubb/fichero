The SVO gold set (#7824, part 1): one folder per page, `page.txt` plus `gold.json` (language, source with url and
licence, statements). Every span is a verbatim slice of `page.txt`; `gold_problems` in
`fichero_server/knowledge/svo_gold.py` checks that, and `test_svo_gold_scorer.py` runs it.

Pages: the four recordings of `tests/unit/llm/golden_catalogue` (our own, synthetic) and public-domain passages:
es (Isabel la Católica's will, 1504; Cortés, Carta primera), en (Pepys, 2 September 1666), fr (Maurault, Histoire
des Abénakis, 1866, which narrates the Jesuit Relations; the Relations themselves are not transcribed on
Wikisource as running text), pt (Caminha), ar (Ibn Battuta), la (Magna Carta). Line breaks in a source are
joined to spaces; nothing else is changed. The four sources of #7823 are not in the set: that issue's pages are
not available to this step.

Baseline (spaCy tier only, no model call):
`cd fichero-server && PYTHONPATH=src python -m fichero_server.knowledge.svo_gold tests/fixtures/svo_gold`.
A page whose language has no spaCy parser, or whose model is not installed, is listed under `skipped_pages` with the
reason and counts as no proposals. fr, pt, ar and la have no parser. No baseline numbers are recorded here: the
engine environment this step ran in has neither `es_core_news_sm` nor `en_core_web_sm`.
