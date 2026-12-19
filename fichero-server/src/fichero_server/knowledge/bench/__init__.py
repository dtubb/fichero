"""The statement-extraction and entity benchmark (#8183): a scorer, dataset loaders, the run and its history.

`scorer` judges gold against predicted entities and statements and knows no language; `datasets` turns a public
dataset into gold in that shape, one loader per dataset, every row tagged with its language; `run` feeds the engine's
free tier the same text and scores what comes back; `history` keeps one row per (date, sha, dataset, language, step,
metric) and prints the change. `python -m fichero_server.knowledge.bench <dataset>` runs one; `... report` prints the table.
"""
